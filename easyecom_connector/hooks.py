app_name = "easyecom_connector"
app_title = "EasyEcom Connector"
app_publisher = "Abhi Luv Singla"
app_description = "EasyEcom connector for ERPNext v16"
app_email = ""
app_license = "MIT"

# ERPNext must be installed on the site before this app can be installed.
required_apps = ["erpnext"]

scheduler_events = {
	"cron": {
		# Refresh the EasyEcom token well before it expires.
		"*/30 * * * *": ["easyecom_connector.tasks.refresh_token_if_needed"],
		# Re-queue failed webhook events whose retry time has passed.
		"*/10 * * * *": ["easyecom_connector.webhooks.retry_failed_webhooks"],
	}
}

# Adds the connector to the Apps screen and links it to its Workspace.
add_to_apps_screen = [
	{
		"name": "easyecom_connector",
		"logo": "https://raw.githubusercontent.com/abhiluvsingla/easyecom_connector/main/easyecom_connector/public/images/easyecom.svg",
		"title": "EasyEcom Connector",
		"route": "/app/easyecom-connector",
	}
]
