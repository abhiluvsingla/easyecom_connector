from urllib.parse import urlparse

import frappe
from frappe.model.document import Document


class EasyEcomAccount(Document):
	def validate(self):
		if self.base_url:
			parsed = urlparse(self.base_url)
			if parsed.scheme != "https" or not parsed.netloc:
				frappe.throw("EasyEcom Base URL must be an https:// address.")
			self.base_url = self.base_url.rstrip("/")

		for row in self.warehouse_mappings or []:
			warehouse_company = frappe.get_cached_value("Warehouse", row.erpnext_warehouse, "company")
			if warehouse_company != self.company:
				frappe.throw(
					f"Warehouse {row.erpnext_warehouse} belongs to {warehouse_company}, "
					f"not {self.company}. Only this company's warehouses can be mapped."
				)

		if self.enabled:
			missing = [
				label
				for label, value in (
					("EasyEcom Base URL", self.base_url),
					("Login Email", self.email),
					("Webhook Secret", self.get_password("webhook_secret", raise_exception=False)),
				)
				if not value
			]
			if missing:
				frappe.throw("Fill these before enabling: " + ", ".join(missing))
