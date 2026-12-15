import unittest

from easyecom_connector.easyecom.matching import CUSTOM_FIELD, ITEM_CODE, match_fieldname, normalize_sku


class TestMatching(unittest.TestCase):
	def test_item_code_mode(self):
		self.assertEqual(match_fieldname(ITEM_CODE, None), "item_code")

	def test_custom_field_mode(self):
		self.assertEqual(match_fieldname(CUSTOM_FIELD, "custom_easyecom_sku"), "custom_easyecom_sku")

	def test_custom_field_requires_name(self):
		for bad in (None, "", "   "):
			with self.assertRaises(ValueError):
				match_fieldname(CUSTOM_FIELD, bad)

	def test_custom_field_rejects_bad_names(self):
		for bad in ("1sku", "sku; drop", "my field"):
			with self.assertRaises(ValueError):
				match_fieldname(CUSTOM_FIELD, bad)

	def test_unknown_mode_rejected(self):
		with self.assertRaises(ValueError):
			match_fieldname("Barcode", None)

	def test_sku_normalization(self):
		self.assertEqual(normalize_sku("  ab-12 "), "AB-12")
		self.assertEqual(normalize_sku(None), "")
