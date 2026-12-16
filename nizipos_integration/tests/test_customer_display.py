from pathlib import Path

import frappe
from frappe.tests import IntegrationTestCase

from nizipos_integration.nizipos_integration import customer_display


class TestCustomerDisplay(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		settings = frappe.get_single("NiziPOS Settings")
		settings.update(
			{
				"enabled": 1,
				"connector_url": "http://127.0.0.1:9121/",
				"api_key": "k7Qm-Display-Key9",
				"volume": 80,
				"brightness": 100,
				"screentime": 300,
			}
		)
		settings.save()
		frappe.clear_document_cache("NiziPOS Settings", "NiziPOS Settings")

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def test_counter_gets_what_it_needs_to_drive_the_display(self):
		settings = customer_display.get_display_settings()
		self.assertEqual(
			(
				settings["connector_url"],
				settings["api_key"],
				settings["qr_text"],
				settings["volume"],
				settings["brightness"],
				settings["screentime"],
			),
			("http://127.0.0.1:9121", "k7Qm-Display-Key9", "SCAN TO PAY", 80, 100, 300),
		)

		doc = frappe.get_single("NiziPOS Settings")
		doc.volume = 0
		doc.brightness = 0
		doc.save()
		frappe.clear_document_cache("NiziPOS Settings", "NiziPOS Settings")
		updated = customer_display.get_display_settings()
		self.assertEqual((updated["volume"], updated["brightness"]), (0, 0))

	def test_off_means_nothing_is_shared(self):
		frappe.db.set_single_value("NiziPOS Settings", "enabled", 0)
		frappe.clear_document_cache("NiziPOS Settings", "NiziPOS Settings")
		self.assertEqual(customer_display.get_display_settings(), {"enabled": False})

	def test_only_users_who_collect_qr_payments_get_the_key(self):
		frappe.set_user("Guest")
		self.assertRaises(frappe.PermissionError, customer_display.get_display_settings)

		# Guest must still be denied even when NiziPOS is disabled.
		frappe.db.set_single_value("NiziPOS Settings", "enabled", 0)
		frappe.clear_document_cache("NiziPOS Settings", "NiziPOS Settings")
		self.assertRaises(frappe.PermissionError, customer_display.get_display_settings)
		frappe.db.set_single_value("NiziPOS Settings", "enabled", 1)
		frappe.clear_document_cache("NiziPOS Settings", "NiziPOS Settings")

		# A user who cannot start a QR payment (Stock User) gets nothing.
		stock_email = "test.stockonly@example.com"
		if not frappe.db.exists("User", stock_email):
			frappe.get_doc(
				{
					"doctype": "User",
					"email": stock_email,
					"first_name": "Stock Only",
					"roles": [{"role": "Stock User"}],
				}
			).insert(ignore_permissions=True)
		frappe.set_user(stock_email)
		self.assertRaises(frappe.PermissionError, customer_display.get_display_settings)

		# A cashier with Sales User may start QR payments, so the display works for them.
		sales_email = "test.salesonly@example.com"
		if not frappe.db.exists("User", sales_email):
			frappe.get_doc(
				{
					"doctype": "User",
					"email": sales_email,
					"first_name": "Sales Only",
					"roles": [{"role": "Sales User"}],
				}
			).insert(ignore_permissions=True)
		frappe.set_user(sales_email)
		settings = customer_display.get_display_settings()
		self.assertEqual(settings["api_key"], "k7Qm-Display-Key9")

		# Authorized Accounts User (collects QR payments on invoices/orders) gets settings
		accounts_email = "test.accountsuser@example.com"
		if not frappe.db.exists("User", accounts_email):
			frappe.get_doc(
				{
					"doctype": "User",
					"email": accounts_email,
					"first_name": "Accounts User",
					"roles": [{"role": "Accounts User"}],
				}
			).insert(ignore_permissions=True)
		frappe.set_user(accounts_email)
		settings = customer_display.get_display_settings()
		self.assertEqual(settings["api_key"], "k7Qm-Display-Key9")

	def test_invalid_and_external_connector_url_rejected(self):
		for bad_url in (
			"javascript:alert(1)",
			"ftp://127.0.0.1:9121",
			"https://malicious.evil.com:9121",
			"http://192.168.1.100:9121",
			"http://2130706433:9121",
			"http://evil@127.0.0.1:9121",
			"http://127.0.0.1:9121/evil",
			"http://127.0.0.1:0",
			"http://127.0.0.1:70000",
			"http://127.0.0.1:notaport",
			"not_a_url",
		):
			settings = frappe.get_single("NiziPOS Settings")
			settings.enabled = 1
			settings.connector_url = bad_url
			with self.assertRaises(frappe.ValidationError, msg=bad_url) as ctx:
				settings.save()
			self.assertNotIsInstance(ctx.exception, frappe.TimestampMismatchError, bad_url)

		settings = frappe.get_single("NiziPOS Settings")
		settings.enabled = 1
		settings.connector_url = "http://127.0.0.1:9121"
		settings.api_key = "bad\r\nX-Injected: 1"
		with self.assertRaises(frappe.ValidationError):
			settings.save()

		for valid_url in ("http://127.0.0.1:9121/", "http://localhost:9121", "https://localhost:9121"):
			settings = frappe.get_single("NiziPOS Settings")
			settings.enabled = 1
			settings.connector_url = valid_url
			settings.save()
			settings.reload()
			self.assertEqual(settings.connector_url, valid_url.rstrip("/"))

	def test_display_text_sanitization(self):
		settings = frappe.get_single("NiziPOS Settings")
		settings.enabled = 1
		settings.connector_url = "http://127.0.0.1:9121"
		settings.qr_text = "SCAN***TO**PAY\r\n"
		settings.paid_text = "DONE****NOW\x00"
		settings.save()
		settings.reload()
		self.assertEqual(settings.qr_text, "SCAN*TO*PAY")
		self.assertEqual(settings.paid_text, "DONE*NOW")

	def test_enabled_requires_api_key(self):
		settings = frappe.get_single("NiziPOS Settings")
		settings.enabled = 1
		settings.connector_url = "http://127.0.0.1:9121"
		settings.api_key = ""
		with self.assertRaises(frappe.ValidationError):
			settings.save()

		settings.reload()
		settings.enabled = 0
		settings.api_key = ""
		settings.save()

		settings.reload()
		settings.enabled = 1
		settings.api_key = None
		with self.assertRaises(frappe.ValidationError):
			settings.save()

	def test_device_control_bounds(self):
		for field, invalid_values in (
			("volume", (-1, 101)),
			("brightness", (-1, 101)),
			("screentime", (-1, 3601)),
		):
			for val in invalid_values:
				settings = frappe.get_single("NiziPOS Settings")
				settings.set(field, val)
				with self.assertRaises(frappe.ValidationError, msg=f"{field}={val}"):
					settings.save()

		settings = frappe.get_single("NiziPOS Settings")
		settings.screentime = 0
		settings.save()
		settings.reload()
		self.assertEqual(settings.screentime, 300)

	def test_client_scripts_contracts(self):
		app_root = Path(__file__).resolve().parent.parent
		bundle = (app_root / "public" / "js" / "customer_display.bundle.js").read_text()
		self.assertIn("can_access_display", bundle)
		self.assertIn("response.status === 403", bundle)
		self.assertIn("status === 401", bundle)
		self.assertIn("auth_warned", bundle)
		self.assertIn("Nizi POS Connector is not reachable.", bundle)
		self.assertIn("device_warned", bundle)
		self.assertIn("Verification Pending", bundle)
		self.assertIn("nizipos.settings = null", bundle)
		self.assertNotIn("frappe.xcall", bundle)

		settings_js = (
			app_root / "nizipos_integration" / "doctype" / "nizipos_settings" / "nizipos_settings.js"
		).read_text()
		self.assertIn("/api/settings", settings_js)
		self.assertIn("body?.results", settings_js)
		self.assertIn("Device Not Connected", settings_js)
		self.assertIn("error?.status", settings_js)
		self.assertNotIn("test_buzzer", settings_js)
