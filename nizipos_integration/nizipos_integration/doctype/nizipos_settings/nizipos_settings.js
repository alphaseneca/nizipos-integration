frappe.ui.form.on("NiziPOS Settings", {
	refresh(frm) {
		frm.page.set_title(__("NiziPOS Device Settings"));
		if (!frm.doc.enabled) return;
		frm.add_custom_button(__("Test Device"), () => test_display(frm));
		frm.add_custom_button(__("Apply Device Settings"), () => apply_device_settings(frm));
	},
	enabled() {
		nizipos.settings = null;
		nizipos.warned = false;
		nizipos.auth_warned = false;
		nizipos.device_warned = false;
		nizipos.command_warned = false;
	},
	after_save() {
		nizipos.settings = null;
		nizipos.warned = false;
		nizipos.auth_warned = false;
		nizipos.device_warned = false;
		nizipos.command_warned = false;
	},
});

function load_saved_settings(frm) {
	if (frm.is_dirty()) {
		frappe.msgprint({
			title: __("Unsaved Changes"),
			indicator: "orange",
			message: __("Please save NiziPOS Settings before continuing."),
		});
		return Promise.resolve(null);
	}
	nizipos.settings = null;
	return nizipos.get_settings().then((settings) => {
		if (!settings.enabled || !settings.connector_url) {
			frappe.msgprint({
				title: __("Settings Not Enabled"),
				indicator: "orange",
				message: __("Please enable NiziPOS Settings and save first."),
			});
			return null;
		}
		return settings;
	});
}

function show_connector_error(connector_url, error) {
	const msg =
		error?.status === 401
			? __(
					"Nizi POS Connector rejected the Integration Key (401 Unauthorized). Check that the key matches the Nizi POS Connector desktop app."
			  )
			: error?.status && error?.message
			? frappe.utils.escape_html(error.message)
			: __(
					"No Nizi POS Connector answered at {0} on this machine. Ensure the Nizi POS Connector service is installed and running.",
					[frappe.utils.escape_html(connector_url)]
			  );
	frappe.msgprint({
		title: error?.status === 401 ? __("Unauthorized") : __("Nizi POS Connector Not Reachable"),
		indicator: "red",
		message: msg,
	});
}

function test_display(frm) {
	load_saved_settings(frm).then((settings) => {
		if (!settings) return;
		fetch(`${settings.connector_url}/api/status`, {
			headers: { "X-API-Key": settings.api_key || "" },
		})
			.then((response) =>
				response.ok ? response.json() : Promise.reject({ status: response.status })
			)
			.then((status) =>
				frappe.msgprint({
					title: status.connected ? __("Display Connected") : __("Connector Running"),
					indicator: status.connected ? "green" : "orange",
					message: status.connected
						? __("Device {0} (firmware {1}) connected on serial port {2}.", [
								frappe.utils.escape_html(status.device_id),
								frappe.utils.escape_html(status.firmware_id),
								frappe.utils.escape_html(status.port),
						  ])
						: __(
								"Nizi POS Connector is running, but no USB/serial display device is connected."
						  ),
				})
			)
			.catch((error) => show_connector_error(settings.connector_url, error));
	});
}

function apply_device_settings(frm) {
	load_saved_settings(frm).then((settings) => {
		if (!settings) return;
		fetch(`${settings.connector_url}/api/settings`, {
			method: "POST",
			headers: {
				"Content-Type": "application/json",
				"X-API-Key": settings.api_key || "",
			},
			body: JSON.stringify({
				volume: settings.volume,
				brightness: settings.brightness,
				screentime: settings.screentime,
			}),
		})
			.then((response) =>
				response
					.json()
					.catch(() => ({}))
					.then((body) => ({ ok: response.ok, status: response.status, body }))
			)
			.then(({ ok, status, body }) => {
				const entries = Object.values(body?.results || {});
				const failed = entries.find((entry) => entry && entry.success === false);
				if (!ok || body?.success === false || failed) {
					const message = body?.error || failed?.error || `HTTP ${status}`;
					if (/not connected/i.test(message)) {
						frappe.msgprint({
							title: __("Device Not Connected"),
							indicator: "orange",
							message: __(
								"Nizi POS Connector is running, but no USB/serial display device is connected."
							),
						});
						return;
					}
					return Promise.reject({ status, message });
				}
				frappe.show_alert(
					{
						message: __(
							"Applied volume ({0}), brightness ({1}), and timeout ({2}s) to Nizi POS Connector.",
							[settings.volume, settings.brightness, settings.screentime]
						),
						indicator: "green",
					},
					5
				);
			})
			.catch((error) => show_connector_error(settings.connector_url, error));
	});
}
