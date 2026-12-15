# EasyEcom Connector

A Frappe app that connects ERPNext v16 to EasyEcom for marketplace orders and returns.

## Design

- **ERPNext is the inventory master.** Goods in, bins and racks, barcode scans, transfers and stock counts happen in ERPNext.
- **The connector pushes stock levels** from ERPNext to EasyEcom, per mapped warehouse.
- **The connector pulls orders and returns** from EasyEcom and creates the matching ERPNext documents. It does not write stock from EasyEcom.

Status: early scaffold. Includes the `EasyEcom Settings` single doctype with a warehouse mapping table. Not yet tested on a live ERPNext site.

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
- Stock push from ERPNext bins to EasyEcom, per mapped warehouse
- Order and return sync from EasyEcom into ERPNext
