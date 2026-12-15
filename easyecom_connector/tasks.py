"""Scheduled tasks and the Frappe-side wiring for the EasyEcom API client. Every job runs per enabled account."""

import datetime as dt

import frappe
import requests
from frappe.utils import get_datetime

from easyecom_connector.easyecom.client import EasyEcomClient

ACCOUNT = "EasyEcom Account"


def _http_transport(method, url, headers, body):
	response = requests.request(method, url, headers=headers, data=body, timeout=30)
	try:
		data = response.json()
	except ValueError:
		data = {}
	return response.status_code, data


def _to_epoch(value) -> float:
	if not value:
		return 0
	return get_datetime(value).replace(tzinfo=dt.timezone.utc).timestamp()


def enabled_accounts() -> list[str]:
	return frappe.get_all(ACCOUNT, filters={"enabled": 1}, pluck="name")


def make_client(account_name: str) -> EasyEcomClient:
	account = frappe.get_doc(ACCOUNT, account_name)

	def store_token(token: str, expires_at: float) -> None:
		# Save through the doc so Password fields are encrypted.
		account.access_token = token
		account.token_expires_at = dt.datetime.fromtimestamp(expires_at, tz=dt.timezone.utc).replace(
			tzinfo=None
		)
		account.flags.ignore_permissions = True
		account.save()

	return EasyEcomClient(
		base_url=account.base_url,
		email=account.email,
		api_key=account.get_password("api_key", raise_exception=False),
		api_secret=account.get_password("api_secret", raise_exception=False),
		transport=_http_transport,
		token=account.get_password("access_token", raise_exception=False) or None,
		token_expires_at=_to_epoch(account.token_expires_at),
		on_token=store_token,
	)


def refresh_token_if_needed():
	"""Scheduled every 30 minutes. Refreshes each enabled account's EasyEcom token before it expires."""
	for name in enabled_accounts():
		try:
			make_client(name).ensure_token()
		except Exception:
			frappe.log_error(title=f"EasyEcom token refresh failed for {name}")
