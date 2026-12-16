"""Browser bridge for the local Nizi POS Connector service.

Per the Nizi POS Connector API specification, the service runs on the cashier's
workstation (127.0.0.1:9121) and authenticates requests with X-API-Key. This module
delivers display configuration only to users who may collect QR payments.
"""

import frappe
from frappe import _
from frappe.utils import cint


@frappe.whitelist(methods=["POST"])
def get_display_settings() -> dict:
	# Whoever may start a QR payment drives the display; settings readers may test it.
	if not (
		frappe.has_permission("Payment Transaction", "create")
		or frappe.has_permission("NiziPOS Settings", "read")
	):
		frappe.throw(_("Not permitted to view Nizi POS Connector settings."), frappe.PermissionError)

	settings = frappe.get_cached_doc("NiziPOS Settings")
	if not settings.enabled or not settings.connector_url:
		return {"enabled": False}

	return {
		"enabled": True,
		"connector_url": (settings.connector_url or "").rstrip("/"),
		"api_key": settings.get_password("api_key", raise_exception=False),
		"volume": cint(settings.volume) if settings.volume is not None else 80,
		"brightness": cint(settings.brightness) if settings.brightness is not None else 100,
		"screentime": cint(settings.screentime) or 300,
		"qr_text": settings.qr_text,
		"paid_text": settings.paid_text,
		"failed_text": settings.failed_text,
	}
