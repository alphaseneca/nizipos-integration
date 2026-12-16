// Listens to Payments Integration QR events and drives the Nizi POS Connector local service.
// Framing follows the Nizi POS Connector API specification (Method 1: Custom API Key):
//   QR shown  -> "QR**<amount>**<text>**<QR text>"
//   Paid      -> "PASS**<amount>**<text>"
//   Not paid  -> "FAIL**<amount>**<text>"
//   Closed    -> "IDLE"
// Display failures never block payment collection or settlement.

frappe.provide("nizipos");

nizipos.settings = null;

nizipos.can_access_display = function () {
	// Same rule as the server: whoever may start a QR payment, or read the settings.
	if (typeof frappe.model?.can_create !== "function") return true;
	return (
		frappe.model.can_create("Payment Transaction") || frappe.model.can_read("NiziPOS Settings")
	);
};

nizipos.get_settings = function () {
	if (!nizipos.can_access_display()) {
		return Promise.resolve({ enabled: false });
	}
	if (!nizipos.settings) {
		nizipos.settings = fetch(
			"/api/method/nizipos_integration.nizipos_integration.customer_display.get_display_settings",
			{
				method: "POST",
				credentials: "same-origin",
				headers: {
					"X-Frappe-CSRF-Token": frappe.csrf_token || "",
					Accept: "application/json",
				},
			}
		)
			.then((response) => {
				if (response.status === 403) {
					return { enabled: false };
				}
				if (!response.ok) {
					throw new Error(`HTTP ${response.status}`);
				}
				return response.json().then((data) => data.message || { enabled: false });
			})
			.catch(() => {
				nizipos.settings = null;
				return { enabled: false };
			});
	}
	return nizipos.settings;
};

// The connector refuses line breaks and control characters, and "**" separates fields.
nizipos.field = (value) =>
	String(value ?? "")
		.replace(/[\x00-\x1f\x7f]/g, " ")
		.replace(/\*{2,}/g, "*")
		.slice(0, 1024);

const OPEN_STATUSES = ["Created", "Initiated", "Pending", "Verification Pending"];

nizipos.send = function (...parts) {
	return nizipos.get_settings().then((settings) => {
		if (!settings.enabled || !settings.connector_url) return;
		return fetch(`${settings.connector_url}/api/command`, {
			method: "POST",
			headers: { "Content-Type": "application/json", "X-API-Key": settings.api_key || "" },
			body: JSON.stringify({ command: parts.map(nizipos.field).join("**") }),
		})
			.then((response) =>
				response
					.json()
					.catch(() => ({}))
					.then((result) => ({ ok: response.ok, status: response.status, result }))
			)
			.then(({ ok, status, result }) => {
				if (status === 401) {
					nizipos.settings = null;
					nizipos.notify_once(
						"auth_warned",
						__(
							"Nizi POS Connector rejected the Integration Key (401 Unauthorized). Check NiziPOS Settings."
						)
					);
					return;
				}
				if (!ok || result.success === false) {
					const errMsg = result.error || `HTTP ${status}`;
					if (/not connected/i.test(errMsg)) {
						nizipos.notify_once(
							"device_warned",
							__(
								"Nizi POS Connector is running, but no USB/serial display device is connected."
							)
						);
						return;
					}
					nizipos.notify_once(
						"command_warned",
						__("Nizi POS Connector error: {0}", [frappe.utils.escape_html(errMsg)])
					);
					return;
				}
			})
			.catch(() => nizipos.unreachable());
	});
};

nizipos.notify_once = function (flag, message) {
	// Once per page: the cashier should know, but the sale is not held up.
	if (nizipos[flag]) return;
	nizipos[flag] = true;
	frappe.show_alert({ message, indicator: "orange" }, 6);
};

nizipos.unreachable = function () {
	nizipos.notify_once("warned", __("Nizi POS Connector is not reachable."));
};

nizipos.amount = (payment) => flt(payment.amount).toFixed(2);

// The payment on the display. A closed QR keeps listening for a late payment, so its
// result can arrive after another QR is shown; only the displayed payment may change it.
nizipos.displayed = null;

$(document).on("qr_payment:shown", (e, payment) =>
	nizipos.get_settings().then((settings) => {
		// A paid or closed payment can be reopened to look at it; it is never shown as payable.
		if (!settings.enabled || !payment?.qr_string || !OPEN_STATUSES.includes(payment.status))
			return;
		nizipos.displayed = { name: payment.name, closed: false };
		nizipos.send(
			"QR",
			nizipos.amount(payment),
			settings.qr_text || "SCAN TO PAY",
			payment.qr_string
		);
	})
);

$(document).on("qr_payment:settled", (e, payment) =>
	nizipos.get_settings().then((settings) => {
		if (!settings.enabled || !payment || payment.name !== nizipos.displayed?.name) return;
		const closed = nizipos.displayed.closed;
		nizipos.displayed = null;
		const paid = payment.status === "Paid";
		// After close the display is already idle: only a late payment is worth showing.
		if (closed && !paid) return;
		// Needs Review: money arrived but is not recorded, so neither paid nor failed.
		if (payment.status === "Needs Review") {
			nizipos.send("IDLE");
			return;
		}
		const amount = payment.currency
			? `${payment.currency} ${nizipos.amount(payment)}`
			: nizipos.amount(payment);
		nizipos.send(
			paid ? "PASS" : "FAIL",
			amount,
			paid
				? settings.paid_text || "Payment successful"
				: settings.failed_text || "Payment not completed"
		);
	})
);

$(document).on("qr_payment:closed", (e, payment) => {
	// A settled payment's PASS/FAIL screen returns to idle on its own (pf_timeout).
	if (payment && !OPEN_STATUSES.includes(payment.status)) return;
	if (payment && payment.name === nizipos.displayed?.name) nizipos.displayed.closed = true;
	nizipos.send("IDLE");
});
