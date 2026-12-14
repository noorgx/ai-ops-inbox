"""One inbox item end to end: attachment text, extraction, checks, then route or queue for review."""
from __future__ import annotations

import logging

from . import db
from .airtable import AirtableSink
from .checks import verdict
from .ocr import text_from_attachment
from .providers import InboxItem, Provider, Refused, Result
from .schemas import Category, Decision, Extraction
from .slack import Notifier

log = logging.getLogger("pipeline")
airtable = AirtableSink()


def process(conn, provider: Provider, notifier: Notifier, *, source: str, external_id: str | None, sender: str,
            subject: str, body: str, files: list[tuple[str, bytes]]) -> dict:
    texts, meta = [], []
    for name, data in files:
        text, method = text_from_attachment(name, data)
        texts.append(text)
        meta.append({"name": name, "method": method, "chars": len(text)})
    item_id, created = db.insert_item(conn, source=source, external_id=external_id, sender=sender, subject=subject,
                                      body=body, attachments=meta)
    if not created:
        existing = conn.execute("SELECT decision, status FROM results WHERE item_id=%s", (item_id,)).fetchone()
        return {"item_id": item_id, "created": False, **(existing or {})}
    item = InboxItem(source=source, subject=subject, sender=sender, body=body, attachments_text=texts)
    try:
        result = provider.extract(item)
        v = verdict(result.extraction)
        decision, reasons = v.decision, v.reasons
    except Refused as e:
        result = Result(Extraction(category=Category.other, summary="model declined"), provider.name, "refused")
        decision, reasons = Decision.review, [str(e)]
    status = {"auto": "routed", "review": "pending_review", "discard": "discarded"}[decision.value]
    db.save_result(conn, item_id, result, decision.value, reasons, status)
    extraction = result.extraction.model_dump(mode="json")
    table = db.route(conn, item_id, extraction) if decision == Decision.auto else None
    if table:
        airtable.push(item_id, extraction)
    if decision == Decision.review:
        notifier.review(item_id, subject=subject, sender=sender, category=result.extraction.category.value,
                        summary=result.extraction.summary, reasons=reasons)
    log.info("item %s: %s -> %s %s", item_id, result.extraction.category.value, decision.value, table or "")
    return {"item_id": item_id, "created": True, "category": result.extraction.category.value,
            "decision": decision.value, "status": status, "routed_to": table, "reasons": reasons}


def review(conn, item_id: int, action: str, user: str) -> dict:
    row = conn.execute("SELECT extraction, status FROM results WHERE item_id=%s", (item_id,)).fetchone()
    if row is None:
        raise KeyError(item_id)
    if row["status"] != "pending_review":
        return {"item_id": item_id, "status": row["status"], "changed": False}  # a second click changes nothing
    status = "approved" if action == "approve" else "rejected"
    conn.execute("UPDATE results SET status=%s, reviewed_by=%s, reviewed_at=now() WHERE item_id=%s AND status='pending_review'",
                 (status, user, item_id))
    table = db.route(conn, item_id, row["extraction"]) if status == "approved" else None
    if table:
        airtable.push(item_id, row["extraction"])
    return {"item_id": item_id, "status": status, "routed_to": table, "changed": True}
