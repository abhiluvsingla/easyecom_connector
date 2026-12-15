"""Inbound EasyEcom webhooks: verify, store, dedupe, process, retry. Each webhook URL names one EasyEcom Account."""

import hashlib
import json
import traceback

import frappe
from frappe.utils import add_to_date, now_datetime

from easyecom_connector.easyecom.retry import next_retry_delay_seconds, should_retry
from easyecom_connector.easyecom.signature import SIGNATURE_HEADER, verify_signature

ACCOUNT_DOCTYPE = "EasyEcom Account"
LOG_DOCTYPE = "EasyEcom Webhook Log"
MAX_ERROR_LENGTH = 5000

# event_type -> handler(payload, account_name). Order, return and product handlers are added in later steps.
HANDLERS = {}


def _event_type(payload: dict) -> str:
	# ASSUMPTION: payload carries an event type under "event" or "event_type".
	return str(payload.get("event_type") or payload.get("event") or "unknown")[:140]


def _event_key(account: str, payload: dict, body: bytes) -> str:
	# ASSUMPTION: payload carries an event id. Otherwise fall back to a hash of the body.
	event_id = payload.get("event_id") or payload.get("id")
	if event_id:
		return f"{account}:{_event_type(payload)}:{event_id}"[:140]
	return f"{account}:body:" + hashlib.sha256(body).hexdigest()


@frappe.whitelist(allow_guest=True)
def receive_webhook(account: str | None = None):
	"""Public endpoint. URL: /api/method/easyecom_connector.webhooks.receive_webhook?account=<company>.

	Rejects unknown, disabled or unsigned requests, stores the event and queues processing.
	"""
	if not account or not frappe.db.exists(ACCOUNT_DOCTYPE, account):
		frappe.throw("Unknown EasyEcom account.", frappe.PermissionError)
	acct = frappe.get_doc(ACCOUNT_DOCTYPE, account)
	if not acct.enabled:
		frappe.throw("EasyEcom account is disabled.", frappe.PermissionError)

	body = frappe.request.get_data() or b""
	signature = frappe.get_request_header(SIGNATURE_HEADER)
	secret = acct.get_password("webhook_secret", raise_exception=False)
	if not verify_signature(secret, body, signature):
		frappe.log_error(title="EasyEcom webhook rejected", message=f"Bad or missing signature for {account}")
		frappe.throw("Invalid signature.", frappe.PermissionError)

	try:
		payload = json.loads(body)
	except ValueError:
		frappe.local.response["http_status_code"] = 400
		return {"status": "invalid_json"}
	if not isinstance(payload, dict):
		frappe.local.response["http_status_code"] = 400
		return {"status": "invalid_payload"}

	key = _event_key(account, payload, body)
	if frappe.db.exists(LOG_DOCTYPE, {"event_key": key}):
		return {"status": "duplicate"}

	try:
		log = frappe.get_doc(
			{
				"doctype": LOG_DOCTYPE,
				"event_key": key,
				"event_type": _event_type(payload),
				"easyecom_account": account,
				"company": acct.company,
				"status": "Queued",
				"attempts": 0,
				"received_at": now_datetime(),
				"payload": body.decode("utf-8", errors="replace"),
			}
		).insert(ignore_permissions=True)
	except frappe.UniqueValidationError:
		# Two deliveries of the same event raced; the other one won.
		return {"status": "duplicate"}

	frappe.enqueue(
		"easyecom_connector.webhooks.process_webhook_log",
		log_name=log.name,
		queue="default",
		enqueue_after_commit=True,
	)
	return {"status": "accepted"}


def process_webhook_log(log_name: str):
	log = frappe.get_doc(LOG_DOCTYPE, log_name)
	if log.status == "Processed":
		return
	try:
		payload = json.loads(log.payload or "{}")
		handler = HANDLERS.get(log.event_type)
		if handler is None:
			log.status = "Ignored"
		else:
			handler(payload, log.easyecom_account)
			log.status = "Processed"
		log.last_error = None
	except Exception:
		log.attempts = (log.attempts or 0) + 1
		log.last_error = traceback.format_exc()[-MAX_ERROR_LENGTH:]
		log.status = "Failed"
		# Past the cap, no retry time is set: the log stays Failed until someone retries it by hand.
		log.next_retry_at = (
			add_to_date(now_datetime(), seconds=next_retry_delay_seconds(log.attempts))
			if should_retry(log.attempts)
			else None
		)
	log.save(ignore_permissions=True)
	frappe.db.commit()


def retry_failed_webhooks():
	"""Scheduled every 10 minutes. Re-queues Failed logs whose retry time has passed."""
	due = frappe.get_all(
		LOG_DOCTYPE,
		filters={"status": "Failed", "next_retry_at": ["<=", now_datetime()]},
		pluck="name",
		limit=100,
	)
	for name in due:
		frappe.db.set_value(LOG_DOCTYPE, name, "status", "Queued")
		frappe.enqueue(
			"easyecom_connector.webhooks.process_webhook_log",
			log_name=name,
			queue="default",
		)
	frappe.db.commit()


@frappe.whitelist()
def retry_log_from_ui(log_name: str):
	"""Manual retry button: reset the attempt counter and queue again."""
	frappe.only_for("System Manager")
	frappe.db.set_value(
		LOG_DOCTYPE, log_name, {"status": "Queued", "attempts": 0, "next_retry_at": None}
	)
	frappe.enqueue(
		"easyecom_connector.webhooks.process_webhook_log", log_name=log_name, queue="default"
	)
	return {"status": "queued"}
