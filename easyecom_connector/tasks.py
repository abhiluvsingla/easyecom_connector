"""Scheduled tasks and the Frappe-side wiring for the EasyEcom API client."""

import datetime as dt

import frappe
import requests
from frappe.utils import get_datetime

from easyecom_connector.easyecom.client import EasyEcomClient

SETTINGS = "EasyEcom Settings"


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
	return get_utc(value).timestamp()


def get_utc(value) -> dt.datetime:
	parsed = get_datetime(value)
	return parsed.replace(tzinfo=dt.timezone.utc)


def _store_token(token: str, expires_at: float) -> None:
	# Save through the doc so Password fields are encrypted.
	settings = frappe.get_single(SETTINGS)
	settings.access_token = token
	settings.token_expires_at = dt.datetime.fromtimestamp(expires_at, tz=dt.timezone.utc).replace(
		tzinfo=None
	)
	settings.flags.ignore_permissions = True
	settings.save()


def make_client(settings=None) -> EasyEcomClient:
	settings = settings or frappe.get_single(SETTINGS)
	if not settings.base_url:
		frappe.throw("Set EasyEcom Base URL in EasyEcom Settings first.")
	return EasyEcomClient(
		base_url=settings.base_url,
		email=settings.email,
		api_key=settings.get_password("api_key", raise_exception=False),
		api_secret=settings.get_password("api_secret", raise_exception=False),
		transport=_http_transport,
		token=settings.get_password("access_token", raise_exception=False) or None,
		token_expires_at=_to_epoch(settings.token_expires_at),
		on_token=_store_token,
	)


def refresh_token_if_needed():
	"""Scheduled every 30 minutes. Refreshes the EasyEcom token before it expires."""
	settings = frappe.get_single(SETTINGS)
	if not settings.enabled:
		return
	try:
		make_client(settings).ensure_token()
	except Exception:
		frappe.log_error(title="EasyEcom token refresh failed")
