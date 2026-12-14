"""Postgres access: items, results, review queue, destination tables."""
from __future__ import annotations

import json
import os
from typing import Any

import psycopg
from psycopg.rows import dict_row

DSN = os.environ.get("DATABASE_URL", "postgresql://inbox:inbox-local-only@localhost:5434/inbox")


def connect() -> psycopg.Connection:
    return psycopg.connect(DSN, autocommit=True, row_factory=dict_row)


def insert_item(conn, *, source: str, external_id: str | None, sender: str, subject: str, body: str,
                attachments: list[dict]) -> tuple[int, bool]:
    """Returns (item id, created). A message seen before returns its existing id and created=False."""
    row = conn.execute(
        "INSERT INTO items (source, external_id, sender, subject, body, attachments) VALUES (%s,%s,%s,%s,%s,%s)"
        " ON CONFLICT (source, external_id) DO NOTHING RETURNING id",
        (source, external_id, sender, subject, body, json.dumps(attachments))).fetchone()
    if row:
        return row["id"], True
    return conn.execute("SELECT id FROM items WHERE source=%s AND external_id=%s", (source, external_id)).fetchone()["id"], False


def save_result(conn, item_id: int, r: Any, decision: str, reasons: list[str], status: str) -> None:
    conn.execute(
        "INSERT INTO results (item_id, provider, model, category, extraction, decision, reasons, input_tokens,"
        " output_tokens, latency_ms, status) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT (item_id) DO NOTHING",
        (item_id, r.provider, r.model, r.extraction.category.value, r.extraction.model_dump_json(), decision,
         json.dumps(reasons), r.input_tokens, r.output_tokens, r.latency_ms, status))


def route(conn, item_id: int, extraction: dict) -> str | None:
    """Write the extracted record to its destination table. Returns the table name."""
    cat = extraction["category"]
    if cat == "invoice" and extraction.get("invoice"):
        i = extraction["invoice"]
        conn.execute("INSERT INTO invoices VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING",
                     (item_id, i["vendor"], i["invoice_number"], i.get("invoice_date"), i.get("due_date"), i["currency"],
                      i["subtotal"], i["tax"], i["total"], i.get("po_number"), json.dumps(i["line_items"])))
        return "invoices"
    if cat == "order" and extraction.get("order"):
        o = extraction["order"]
        conn.execute("INSERT INTO orders VALUES (%s,%s,%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING",
                     (item_id, o["customer"], o.get("customer_email"), o.get("order_reference"), json.dumps(o["items"]),
                      o.get("requested_delivery"), o.get("shipping_address")))
        return "orders"
    if cat == "lead" and extraction.get("lead"):
        ld = extraction["lead"]
        conn.execute("INSERT INTO leads VALUES (%s,%s,%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING",
                     (item_id, ld["name"], ld.get("email"), ld.get("company"), ld.get("phone"), ld["interest"], ld.get("budget")))
        return "leads"
    return None
