import re
from urllib.parse import urlparse

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint

LOOPBACK_HOSTS = {"127.0.0.1", "localhost", "::1", "[::1]"}


class NiziPOSSettings(Document):
	def validate(self):
		self.sanitize_display_texts()
		self.validate_device_controls()
		if not self.enabled and not self.connector_url:
			return
		if self.enabled:
			if not self.connector_url:
				frappe.throw(_("Connector URL is required when NiziPOS is enabled."))
			secret = self.get_password("api_key", raise_exception=False)
			if not (self.api_key or "").strip() or not secret:
				frappe.throw(_("Integration Key is required when NiziPOS is enabled."))
			if any(ch in secret for ch in ("\r", "\n", "\x00")):
				frappe.throw(_("Integration Key must not contain line breaks or control characters."))
		if self.connector_url:
			self.validate_connector_url()

	def validate_device_controls(self):
		if self.volume is not None and not (0 <= cint(self.volume) <= 100):
			frappe.throw(_("Volume must be between 0 and 100."))
		if self.brightness is not None and not (0 <= cint(self.brightness) <= 100):
			frappe.throw(_("Brightness must be between 0 and 100."))
		if self.screentime is None or cint(self.screentime) == 0:
			self.screentime = 300
		elif not (1 <= cint(self.screentime) <= 3600):
			frappe.throw(_("Screen Timeout must be between 1 and 3600 seconds."))

	def validate_connector_url(self):
		url = self.connector_url.strip()
		parsed = urlparse(url)
		try:
			port = parsed.port
		except ValueError:
			frappe.throw(
				_("Connector URL must be a valid HTTP or HTTPS address (e.g. http://127.0.0.1:9121).")
			)
		if port is not None and not (1 <= port <= 65535):
			frappe.throw(_("Connector URL port must be between 1 and 65535."))
		if (
			parsed.scheme not in ("http", "https")
			or not parsed.netloc
			or parsed.username
			or parsed.password
			or parsed.path not in ("", "/")
			or parsed.params
			or parsed.query
			or parsed.fragment
		):
			frappe.throw(
				_("Connector URL must be a valid HTTP or HTTPS origin (e.g. http://127.0.0.1:9121).")
			)

		hostname = (parsed.hostname or "").lower()
		if hostname not in LOOPBACK_HOSTS:
			frappe.throw(
				_(
					"Connector URL must point to the local cashier machine (127.0.0.1 or localhost) to prevent credential exfiltration."
				)
			)

		self.connector_url = url.rstrip("/")

	def sanitize_display_texts(self):
		for field in ("qr_text", "paid_text", "failed_text"):
			val = self.get(field)
			if val:
				cleaned = re.sub(r"[\x00-\x1f\x7f]", " ", val)
				cleaned = re.sub(r"\*{2,}", "*", cleaned).strip()
				self.set(field, cleaned[:40])
