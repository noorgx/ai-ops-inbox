"""Slack approvals: a Block Kit message with Approve / Reject for each review item; button clicks come back
to /slack/actions and are verified with the signing secret. Without a token, messages are logged (local mode)."""
from __future__ import annotations

import json
import logging
import os

from slack_sdk import WebClient
from slack_sdk.signature import SignatureVerifier

log = logging.getLogger("slack")


def review_blocks(item_id: int, subject: str, sender: str, category: str, summary: str, reasons: list[str]) -> list[dict]:
    return [
        {"type": "header", "text": {"type": "plain_text", "text": f"Review needed: {category}"[:150]}},
        {"type": "section", "text": {"type": "mrkdwn", "text": f"*{subject or '(no subject)'}*\nFrom: {sender}\n{summary}"}},
        {"type": "context", "elements": [{"type": "mrkdwn", "text": "Why: " + "; ".join(reasons)[:2900]}]},
        {"type": "actions", "block_id": f"review-{item_id}", "elements": [
            {"type": "button", "style": "primary", "text": {"type": "plain_text", "text": "Approve"},
             "action_id": "approve", "value": str(item_id)},
            {"type": "button", "style": "danger", "text": {"type": "plain_text", "text": "Reject"},
             "action_id": "reject", "value": str(item_id)},
        ]},
    ]


class Notifier:
    def __init__(self) -> None:
        token = os.environ.get("SLACK_BOT_TOKEN")
        self.channel = os.environ.get("SLACK_CHANNEL", "#ops-review")
        self.client = WebClient(token=token) if token else None
        self.sent: list[dict] = []  # local mode keeps the last messages for the review page and tests

    def review(self, item_id: int, **kw) -> None:
        blocks = review_blocks(item_id, **kw)
        if self.client is None:
            self.sent.append({"item_id": item_id, "blocks": blocks})
            log.info("slack (local mode) review item %s: %s", item_id, kw.get("summary"))
            return
        self.client.chat_postMessage(channel=self.channel, text=f"Review needed: item {item_id}", blocks=blocks)


def parse_action(body: bytes, headers: dict, secret: str | None) -> tuple[str, int, str]:
    """Verify the Slack signature and return (action, item_id, user). Raises PermissionError on a bad signature."""
    if not secret or not SignatureVerifier(secret).is_valid_request(body, headers):
        raise PermissionError("invalid Slack signature")
    from urllib.parse import parse_qs
    payload = json.loads(parse_qs(body.decode())["payload"][0])
    action = payload["actions"][0]
    return action["action_id"], int(action["value"]), payload.get("user", {}).get("username", "slack-user")
