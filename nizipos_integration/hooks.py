app_name = "nizipos_integration"
app_title = "NiziPOS Integration"
app_publisher = "alphaseneca"
app_description = "Shows dynamic QR payments on the Nizi POS Connector display"
app_email = "87013161+alphaseneca@users.noreply.github.com"
app_license = "gpl-3.0"

# Frappe installs these first and refuses to uninstall them while this app is installed.
required_apps = ["payments_integration"]

# Drives the Nizi POS Connector display from Payments Integration browser events.
app_include_js = "customer_display.bundle.js"

before_uninstall = "nizipos_integration.uninstall.before_uninstall"
