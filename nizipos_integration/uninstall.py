import frappe


def before_uninstall():
	# Frappe drops the doctype but leaves a single's values and saved passwords.
	frappe.db.delete("Singles", {"doctype": "NiziPOS Settings"})
	frappe.db.delete("__Auth", {"doctype": "NiziPOS Settings"})
