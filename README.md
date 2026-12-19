# NiziPOS Integration

Shows dynamic QR payments on the **Nizi POS Connector** display at each counter.
Payments themselves are initiated and confirmed by **Payments Integration**; this
app only mirrors the UI state to the counter hardware.

NiziPOS is a customer display. This app only connects to the **Nizi POS Connector** app running
on the counter PC, through its local API, and tells it what to show. It is not a payment provider:
it takes no payments, holds no money and records no payment; the payment providers are Fonepay and
NepalPay, in Payments Integration.

Built from the Nizi POS Connector API specification (Method 1: Direct Integration
with Custom Key).

## How it works

The **Nizi POS Connector** background service runs on each cashier's PC (`http://127.0.0.1:9121`).
Payments Integration emits browser events (`qr_payment:shown`, `qr_payment:settled`,
`qr_payment:closed`); this app translates them into `POST /api/command` calls with
`X-API-Key`:

| Payment event | Command |
|---|---|
| QR shown (open payments only) | `QR**<amount>**<text>**<QR text>` |
| Paid | `PASS**<currency> <amount>**<text>` |
| Not paid (failed, expired, cancelled) | `FAIL**<currency> <amount>**<text>` |
| Needs Review (received, not recorded) | `IDLE` |
| Closed before paying | `IDLE` |

Only the payment on the display changes it. After the QR window is closed, the display
shows a late payment's `PASS`, but no `FAIL`, and nothing once another QR is shown.

If Nizi POS Connector is offline or unreachable, the cashier sees one non-blocking
notice per page and payment collection proceeds normally.

## Setup

1. On every counter PC, install **Nizi POS Connector** and configure a shared custom key
   (Settings > Set Custom Key).
2. In **NiziPOS Settings**: enable the integration, keep the loopback Connector URL
   (`http://127.0.0.1:9121`), enter the Integration Key, and customize display texts if needed.
3. Open **NiziPOS Settings** at a counter and click **Test Device** (to verify display
   connectivity and firmware) and **Apply Device Settings** (to push volume, brightness,
   and screen timeout).

Nizi POS Connector must allow browser CORS requests from your ERPNext origin (including
`Access-Control-Allow-Private-Network: true` over HTTPS).

## Roles

Only System Managers and Accounts Managers can view or edit **NiziPOS Settings**.
The Integration Key is returned only to users who may create a Payment Transaction (start a
QR payment) or read NiziPOS Settings, because their browser communicates directly with the
local loopback Nizi POS Connector service.

## Requirements

- Frappe and ERPNext `version-16`, Payments Integration

## Install

```bash
bench get-app https://github.com/alphaseneca/nizipos-integration.git --branch main
bench --site <site> install-app nizipos_integration
```

## License

GNU General Public License v3.0. See [license.txt](license.txt).
