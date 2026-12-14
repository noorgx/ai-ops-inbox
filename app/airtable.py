"""Optional Airtable destination: mirrors routed invoices, orders and leads into tables of the same name.

Enabled when AIRTABLE_TOKEN and AIRTABLE_BASE_ID are set; Postgres stays the system of record.
"""
from __future__ import annotations

import logging
import os

import requests

log = logging.getLogger("airtable")
TABLES = {"invoice": "Invoices", "order": "Orders", "lead": "Leads"}


def fields_for(item_id: int, extraction: dict) -> tuple[str, dict] | None:
    cat = extraction["category"]
    if cat == "invoice" and extraction.get("invoice"):
        i = extraction["invoice"]
        return TABLES[cat], {"Item": item_id, "Vendor": i["vendor"], "Invoice number": i["invoice_number"],
                             "Invoice date": i.get("invoice_date"), "Due date": i.get("due_date"), "Currency": i["currency"],
                             "Total": float(i["total"]), "Lines": len(i["line_items"])}
    if cat == "order" and extraction.get("order"):
        o = extraction["order"]
        return TABLES[cat], {"Item": item_id, "Customer": o["customer"], "Email": o.get("customer_email"),
                             "Reference": o.get("order_reference"), "Lines": len(o["items"])}
    if cat == "lead" and extraction.get("lead"):
        ld = extraction["lead"]
        return TABLES[cat], {"Item": item_id, "Name": ld["name"], "Email": ld.get("email"), "Company": ld.get("company"),
                             "Interest": ld["interest"], "Budget": ld.get("budget")}
    return None


class AirtableSink:
    def __init__(self, api=None) -> None:
        token, self.base = os.environ.get("AIRTABLE_TOKEN"), os.environ.get("AIRTABLE_BASE_ID")
        if api is None and token and self.base:
            from pyairtable import Api
            api = Api(token)
        self.api = api

    @property
    def enabled(self) -> bool:
        return self.api is not None and bool(self.base)

    def push(self, item_id: int, extraction: dict) -> str | None:
        if not self.enabled or (mapped := fields_for(item_id, extraction)) is None:
            return None
        table, fields = mapped
        try:
            record = self.api.table(self.base, table).create({k: v for k, v in fields.items() if v is not None}, typecast=True)
            return record["id"]
        except requests.RequestException as e:  # Airtable is a mirror: a failure is logged, the Postgres row stands
            log.warning("airtable push failed for item %s: %s", item_id, e)
            return None
