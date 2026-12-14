"""Against the running stack (docker compose up): intake idempotency, review queue, signed Slack actions."""
import hashlib
import hmac
import json
import os
import time
import uuid
from urllib.parse import urlencode

import httpx
import pytest

pytestmark = pytest.mark.stack
API = os.environ.get("API_URL", "http://localhost:8000")
SECRET = os.environ.get("SLACK_SIGNING_SECRET", "local-test-signing-secret")


@pytest.fixture(scope="module")
def api():
    with httpx.Client(base_url=API, timeout=60) as c:
        try:
            c.get("/health").raise_for_status()
        except httpx.HTTPError:
            pytest.skip("stack not running")
        yield c


def lead(api, with_email: bool):
    ext = f"test-{uuid.uuid4().hex[:8]}"
    body = "Name: Test Person\nCompany: Testco\n" + ("Email: t@testco.example.test\n" if with_email else "") + \
           "Message: We want a demo of your billing product."
    return ext, api.post("/items", json={"source": "form", "external_id": ext, "sender": "website form",
                                         "subject": "Contact form", "body": body}).json()


def test_same_message_twice_is_one_item(api):
    ext, first = lead(api, True)
    again = api.post("/items", json={"source": "form", "external_id": ext, "body": "changed"}).json()
    assert first["created"] is True and again["created"] is False and again["item_id"] == first["item_id"]


def test_review_approve_routes_once(api):
    _, item = lead(api, with_email=False)
    assert item["decision"] == "review" and item["status"] == "pending_review"
    first = api.post(f"/review/{item['item_id']}/approve").json()
    second = api.post(f"/review/{item['item_id']}/approve").json()
    assert first == {"item_id": item["item_id"], "status": "approved", "routed_to": "leads", "changed": True}
    assert second["changed"] is False


def signed(payload, secret=SECRET):
    body = urlencode({"payload": json.dumps(payload)})
    ts = str(int(time.time()))
    sig = "v0=" + hmac.new(secret.encode(), f"v0:{ts}:{body}".encode(), hashlib.sha256).hexdigest()
    return body, {"X-Slack-Request-Timestamp": ts, "X-Slack-Signature": sig, "Content-Type": "application/x-www-form-urlencoded"}


def test_slack_reject_button(api):
    _, item = lead(api, with_email=False)
    body, headers = signed({"actions": [{"action_id": "reject", "value": str(item["item_id"])}], "user": {"username": "ops.lead"}})
    r = api.post("/slack/actions", content=body, headers=headers)
    assert r.status_code == 200 and "rejected by ops.lead" in r.json()["text"]


def test_slack_forged_request_is_refused(api):
    body, headers = signed({"actions": [{"action_id": "approve", "value": "1"}], "user": {"username": "x"}}, secret="wrong")
    assert api.post("/slack/actions", content=body, headers=headers).status_code == 401


def test_review_page_renders(api):
    r = api.get("/review", headers={"accept": "text/html"})
    assert r.status_code == 200 and "Needs a person" in r.text
    assert "built-in method" not in r.text  # Jinja: stats.items is the dict method, not the key
