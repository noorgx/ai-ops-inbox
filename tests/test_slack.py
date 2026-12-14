import hashlib
import hmac
import json
import time
from urllib.parse import urlencode

import pytest

from app.slack import parse_action, review_blocks

SECRET = "test-signing-secret"


def signed(payload: dict, secret=SECRET, ts=None):
    body = urlencode({"payload": json.dumps(payload)}).encode()
    ts = str(ts or int(time.time()))
    sig = "v0=" + hmac.new(secret.encode(), f"v0:{ts}:".encode() + body, hashlib.sha256).hexdigest()
    return body, {"x-slack-request-timestamp": ts, "x-slack-signature": sig}


PAYLOAD = {"actions": [{"action_id": "approve", "value": "42"}], "user": {"username": "ops.lead"}}


def test_valid_signature_returns_action():
    body, headers = signed(PAYLOAD)
    assert parse_action(body, headers, SECRET) == ("approve", 42, "ops.lead")


def test_forged_signature_is_rejected():
    body, headers = signed(PAYLOAD, secret="someone-else")
    with pytest.raises(PermissionError):
        parse_action(body, headers, SECRET)


def test_stale_timestamp_is_rejected():
    body, headers = signed(PAYLOAD, ts=int(time.time()) - 3600)
    with pytest.raises(PermissionError):
        parse_action(body, headers, SECRET)


def test_review_message_has_both_buttons_for_the_item():
    blocks = review_blocks(7, subject="Invoice", sender="a@b.example.test", category="invoice", summary="s", reasons=["total"])
    actions = blocks[-1]["elements"]
    assert [a["action_id"] for a in actions] == ["approve", "reject"] and all(a["value"] == "7" for a in actions)
