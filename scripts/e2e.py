"""End to end through the real intake (SMTP -> Mailpit -> n8n schedule -> API; form -> n8n webhook -> API),
then compare every routed decision with the dataset's ground truth. Exit 1 on a regression."""
import json
import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MAILPIT = os.environ.get("MAILPIT_URL", "http://localhost:8025")
API = os.environ.get("API_URL", "http://localhost:8000")
MIN_DECISION_ACCURACY = float(os.environ.get("MIN_DECISION_ACCURACY", "0.7"))


def get(url):
    with urllib.request.urlopen(url, timeout=30) as r:
        return json.loads(r.read())


def psql(sql):
    out = subprocess.run(["docker", "compose", "exec", "-T", "db", "psql", "-U", "inbox", "-d", "inbox", "-tAc", sql],
                         cwd=ROOT, capture_output=True, text=True, check=True).stdout
    return [line.split("|") for line in out.strip().splitlines() if line]


def main() -> int:
    psql("TRUNCATE invoices, orders, leads, results, items RESTART IDENTITY CASCADE")
    urllib.request.urlopen(urllib.request.Request(f"{MAILPIT}/api/v1/messages", method="DELETE"), timeout=30)
    subprocess.run([sys.executable, str(ROOT / "scripts" / "send_samples.py")], check=True)
    deadline = time.time() + 300
    while time.time() < deadline:  # n8n polls the mailbox every minute
        if get(f"{MAILPIT}/api/v1/messages?limit=1")["unread"] == 0 and get(f"{API}/stats")["items"] >= 50:
            break
        time.sleep(10)
    stats = get(f"{API}/stats")
    truth = {it["id"]: it["truth"] for it in json.loads((ROOT / "eval" / "data" / "items.json").read_text())}
    rows = psql("SELECT coalesce(split_part(i.external_id, '@', 1), ''), r.decision FROM items i JOIN results r ON r.item_id = i.id")
    scored = [(ext, dec, truth[ext]["decision"]) for ext, dec in rows if ext in truth]
    correct = sum(dec == want for _, dec, want in scored)
    acc = correct / len(scored) if scored else 0
    print(f"items {stats['items']} (auto {stats['auto']}, review {stats['pending']}, spam {stats['discarded']}); "
          f"decisions matching ground truth {correct}/{len(scored)} = {acc:.2f}")
    for ext, dec, want in sorted(scored):
        if dec != want:
            print(f"  {ext}: got {dec}, want {want}")
    ok = stats["items"] == 50 and len(scored) == 50 and acc >= MIN_DECISION_ACCURACY
    print("e2e ok" if ok else "e2e FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
