# EasyEcom Connector

A Frappe app that connects ERPNext v16 to EasyEcom: orders, inventory, returns and products.

Status: early scaffold. Includes the `EasyEcom Settings` single doctype only.

## Install into a bench

```bash
bench get-app https://github.com/abhiluvsingla/easyecom_connector --branch main
bench --site <site> install-app easyecom_connector
bench --site <site> migrate
```

Requires ERPNext to be installed on the site first.

## Planned

- Token refresh job
- Signed webhook endpoint with dedupe and a retry log
- Order, inventory, returns and product sync
