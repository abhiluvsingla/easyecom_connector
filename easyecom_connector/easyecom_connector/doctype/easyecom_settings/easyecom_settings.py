from urllib.parse import urlparse

import frappe
from frappe.model.document import Document


class EasyEcomSettings(Document):
	def validate(self):
		if self.base_url:
			parsed = urlparse(self.base_url)
			if parsed.scheme != "https" or not parsed.netloc:
				frappe.throw("EasyEcom Base URL must be an https:// address.")
			self.base_url = self.base_url.rstrip("/")
