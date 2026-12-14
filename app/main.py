"""HTTP API: intake (Mailpit message, web form, upload), review queue (page + Slack buttons), stats."""
from __future__ import annotations

import base64
import logging
import os
from pathlib import Path

import httpx
from fastapi import FastAPI, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel

from . import db, pipeline
from .providers import from_env
from .slack import Notifier, parse_action

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
MAILPIT = os.environ.get("MAILPIT_URL", "http://localhost:8025")
app = FastAPI(title="AI Ops Inbox", version="1.0.0")
templates = Jinja2Templates(directory=str(Path(__file__).parent / "templates"))
provider = from_env()
notifier = Notifier()


class Attachment(BaseModel):
    name: str
    content_b64: str


class ItemIn(BaseModel):
    source: str = "upload"
    external_id: str | None = None
    sender: str = ""
    subject: str = ""
    body: str = ""
    attachments: list[Attachment] = []


@app.get("/health")
def health() -> dict:
    with db.connect() as conn:
        conn.execute("SELECT 1")
    return {"status": "ok", "provider": provider.name}


@app.post("/items")
def create_item(item: ItemIn) -> dict:
    files = [(a.name, base64.b64decode(a.content_b64)) for a in item.attachments]
    with db.connect() as conn:
        return pipeline.process(conn, provider, notifier, source=item.source, external_id=item.external_id,
                                sender=item.sender, subject=item.subject, body=item.body, files=files)


@app.post("/intake/mailpit/{message_id}")
def intake_mailpit(message_id: str) -> dict:
    """n8n passes a Mailpit message id; the API fetches the message and its attachments itself."""
    with httpx.Client(base_url=MAILPIT, timeout=30) as mp:
        r = mp.get(f"/api/v1/message/{message_id}")
        if r.status_code == 404:
            raise HTTPException(404, "message not found")
        r.raise_for_status()
        m = r.json()
        files = [(a["FileName"], mp.get(f"/api/v1/message/{message_id}/part/{a['PartID']}").content)
                 for a in m.get("Attachments", [])]
        sender = m["From"].get("Name") or ""
        sender = f"{sender} <{m['From']['Address']}>" if sender else m["From"]["Address"]
        with db.connect() as conn:
            out = pipeline.process(conn, provider, notifier, source="email", external_id=m["MessageID"] or message_id,
                                   sender=sender, subject=m.get("Subject", ""), body=m.get("Text", ""), files=files)
        mp.put("/api/v1/messages", json={"IDs": [message_id], "Read": True})
    return out


@app.post("/forms/contact")
def contact_form(name: str = Form(...), email: str = Form(""), company: str = Form(""), message: str = Form(...),
                 submission_id: str | None = Form(None)) -> dict:
    body = f"Name: {name}\nCompany: {company}\n" + (f"Email: {email}\n" if email else "") + f"Message: {message}"
    with db.connect() as conn:
        return pipeline.process(conn, provider, notifier, source="form", external_id=submission_id, sender="website form",
                                subject="Contact form", body=body, files=[])


@app.get("/review", response_class=HTMLResponse)
def review_page(request: Request) -> HTMLResponse:
    with db.connect() as conn:
        rows = conn.execute(
            "SELECT i.id, i.sender, i.subject, i.received_at, r.category, r.reasons, r.extraction->>'summary' AS summary"
            " FROM results r JOIN items i ON i.id = r.item_id WHERE r.status = 'pending_review' ORDER BY i.id").fetchall()
        stats = stats_query(conn)
    return templates.TemplateResponse(request, "review.html", {"rows": rows, "stats": stats})


@app.post("/review/{item_id}/{action}")
def review_action(item_id: int, action: str, request: Request):
    if action not in ("approve", "reject"):
        raise HTTPException(400, "action must be approve or reject")
    with db.connect() as conn:
        try:
            out = pipeline.review(conn, item_id, action, user="review-page")
        except KeyError:
            raise HTTPException(404, "item not found") from None
    if "text/html" in request.headers.get("accept", ""):
        return RedirectResponse("/review", status_code=303)
    return out


@app.post("/slack/actions")
async def slack_actions(request: Request) -> dict:
    body = await request.body()
    try:
        action, item_id, user = parse_action(body, dict(request.headers), os.environ.get("SLACK_SIGNING_SECRET"))
    except PermissionError:
        raise HTTPException(401, "invalid signature") from None
    with db.connect() as conn:
        out = pipeline.review(conn, item_id, action, user=f"slack:{user}")
    return {"text": f"Item {item_id}: {out['status']} by {user}", "replace_original": True}


def stats_query(conn) -> dict:
    row = conn.execute(
        "SELECT count(*) AS items, count(*) FILTER (WHERE decision='auto') AS auto,"
        " count(*) FILTER (WHERE status='pending_review') AS pending, count(*) FILTER (WHERE status='approved') AS approved,"
        " count(*) FILTER (WHERE status='rejected') AS rejected, count(*) FILTER (WHERE decision='discard') AS discarded,"
        " coalesce(sum(input_tokens),0) AS input_tokens, coalesce(sum(output_tokens),0) AS output_tokens FROM results").fetchone()
    return dict(row)


@app.get("/stats")
def stats() -> dict:
    with db.connect() as conn:
        return stats_query(conn)
