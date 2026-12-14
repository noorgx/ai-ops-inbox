"""Push the labeled dataset through the real intake: emails over SMTP to Mailpit, forms to the n8n webhook."""
import json
import os
import smtplib
import sys
import time
import urllib.error
import urllib.request
from email.message import EmailMessage
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "eval" / "data"
SMTP = (os.environ.get("SMTP_HOST", "localhost"), int(os.environ.get("SMTP_PORT", "1025")))
WEBHOOK = os.environ.get("FORM_WEBHOOK", "http://localhost:5678/webhook/contact")


def main() -> int:
    items = json.loads((DATA / "items.json").read_text())
    sent = forms = 0
    with smtplib.SMTP(*SMTP) as smtp:
        for it in items:
            if it["source"] != "email":
                continue
            msg = EmailMessage()
            msg["From"] = it["sender"] if "<" in it["sender"] else f"<{it['sender']}>"
            msg["To"] = "ops@acme.example.test"
            msg["Subject"] = it["subject"]
            msg["Message-ID"] = f"<{it['id']}@dataset.example.test>"
            msg.set_content(it["body"])
            for name in it["attachments"]:
                data = (DATA / "files" / name).read_bytes()
                maintype, subtype = ("application", "pdf") if name.endswith(".pdf") else ("image", "png")
                msg.add_attachment(data, maintype=maintype, subtype=subtype, filename=name)
            smtp.send_message(msg)
            sent += 1
    for it in items:
        if it["source"] != "form":
            continue
        fields = dict(line.split(": ", 1) for line in it["body"].splitlines() if ": " in line)
        payload = {"name": fields.get("Name", ""), "email": fields.get("Email", ""), "company": fields.get("Company", ""),
                   "message": fields.get("Message", ""), "submission_id": it["id"]}
        req = urllib.request.Request(WEBHOOK, data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"})
        for attempt in range(13):
            try:
                with urllib.request.urlopen(req, timeout=120) as r:
                    r.read()
                break
            except urllib.error.HTTPError as e:
                # Right after a restart n8n is healthy before its published webhooks are registered (404).
                if e.code != 404 or attempt == 12:
                    raise
                time.sleep(5)
        forms += 1
    print(f"sent {sent} emails to Mailpit, {forms} forms to the n8n webhook")
    return 0


if __name__ == "__main__":
    sys.exit(main())
