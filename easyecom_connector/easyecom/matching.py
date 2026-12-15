"""Pure helpers for matching EasyEcom SKUs to ERPNext items. No Frappe imports."""

ITEM_CODE = "Item Code"
CUSTOM_FIELD = "Custom Field"


def match_fieldname(match_by: str, custom_field: str | None) -> str:
	"""Return the Item fieldname that holds the EasyEcom SKU for this account."""
	if match_by == ITEM_CODE:
		return "item_code"
	if match_by == CUSTOM_FIELD:
		name = (custom_field or "").strip()
		if not name or not name.replace("_", "").isalnum() or name[0].isdigit():
			raise ValueError("A valid custom field name is required when matching by Custom Field.")
		return name
	raise ValueError(f"Unknown match mode: {match_by!r}")


def normalize_sku(sku: str | None) -> str:
	"""SKUs are compared case-insensitively with surrounding spaces removed."""
	return (sku or "").strip().upper()
