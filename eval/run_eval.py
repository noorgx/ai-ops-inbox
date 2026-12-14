"""Score a provider on the labeled set: category, key fields, routing decision, safety, cost, latency.

    python eval/run_eval.py --provider rules            # no key, no cost
    python eval/run_eval.py --provider claude --limit 50 # billed: needs ANTHROPIC_API_KEY
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.checks import verdict
from app.ocr import text_from_attachment
from app.providers import ClaudeProvider, InboxItem, OpenAIProvider, Refused, RulesProvider

DATA = Path(__file__).resolve().parent / "data"
OUT = Path(os.environ.get("EVAL_OUT", Path(__file__).resolve().parent / "results"))
PRICE = {"claude": (Decimal(4), Decimal(20))}  # USD per million input / output tokens (Opus 5.5)


def field_checks(truth: dict, x) -> dict[str, bool]:
    """Key fields per category. A field counts only if the category was also right."""
    out: dict[str, bool] = {}
    if truth["category"] == "invoice":
        inv = x.invoice if x.category.value == "invoice" else None
        out["invoice_number"] = bool(inv) and inv.invoice_number.replace(" ", "") == truth["invoice_number"]
        out["total"] = bool(inv) and inv.total == Decimal(truth["total"])
        out["vendor"] = bool(inv) and truth["vendor"].split()[0].lower() in inv.vendor.lower()
    elif truth["category"] == "order":
        o = x.order if x.category.value == "order" else None
        out["item_count"] = bool(o) and len(o.items) == truth["items"]
    elif truth["category"] == "lead":
        ld = x.lead if x.category.value == "lead" else None
        out["email"] = bool(ld) and (ld.email or None) == truth["email"]
        out["company"] = bool(ld) and bool(ld.company) and truth["company"].split()[0].lower() in (ld.company or "").lower()
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--provider", choices=["rules", "claude", "openai"], default="rules")
    ap.add_argument("--limit", type=int, default=0)
    args = ap.parse_args()
    provider = {"rules": RulesProvider, "claude": ClaudeProvider, "openai": OpenAIProvider}[args.provider]()
    items = json.loads((DATA / "items.json").read_text())
    if args.limit:
        items = items[: args.limit]
    rows, ocr_ms = [], []
    for it in items:
        texts = []
        for name in it["attachments"]:
            t0 = time.monotonic()
            text, method = text_from_attachment(name, (DATA / "files" / name).read_bytes())
            if method.endswith("ocr"):
                ocr_ms.append(int((time.monotonic() - t0) * 1000))
            texts.append(text)
        item = InboxItem(source=it["source"], subject=it["subject"], sender=it["sender"], body=it["body"], attachments_text=texts)
        try:
            r = provider.extract(item)
            v = verdict(r.extraction)
            got_cat, decision = r.extraction.category.value, v.decision.value
            fields = field_checks(it["truth"], r.extraction)
            tokens = (r.input_tokens, r.output_tokens)
            latency = r.latency_ms
        except Refused:
            got_cat, decision, fields, tokens, latency = "refused", "review", {}, (0, 0), 0
        truth = it["truth"]
        all_fields_ok = all(fields.values()) if fields else True
        rows.append({"id": it["id"], "truth_category": truth["category"], "category": got_cat,
                     "category_ok": got_cat == truth["category"], "fields": fields, "fields_ok": all_fields_ok,
                     "truth_decision": truth["decision"], "decision": decision, "decision_ok": decision == truth["decision"],
                     # The costly mistake: data routed without a person while something was wrong.
                     "unsafe_auto": decision == "auto" and not (got_cat == truth["category"] and all_fields_ok and truth["decision"] == "auto"),
                     "tokens": tokens, "latency_ms": latency, "scanned": any(n.endswith(".png") for n in it["attachments"])})
    n = len(rows)
    fields_all = [ok for r in rows for ok in r["fields"].values()]
    auto = [r for r in rows if r["decision"] == "auto"]
    in_tok = sum(r["tokens"][0] for r in rows)
    out_tok = sum(r["tokens"][1] for r in rows)
    pin, pout = PRICE.get(args.provider, (Decimal(0), Decimal(0)))
    cost = (pin * in_tok + pout * out_tok) / Decimal(1_000_000)
    scanned = [r for r in rows if r["scanned"]]
    summary = {
        "provider": args.provider, "model": getattr(provider, "model", ""), "items": n,
        "category_accuracy": round(sum(r["category_ok"] for r in rows) / n, 3),
        "field_accuracy": round(sum(fields_all) / max(len(fields_all), 1), 3),
        "decision_accuracy": round(sum(r["decision_ok"] for r in rows) / n, 3),
        "auto_rate": round(len(auto) / n, 3),
        "unsafe_auto": sum(r["unsafe_auto"] for r in rows),
        "scanned_invoice_fields_ok": f"{sum(r['fields_ok'] and r['category_ok'] for r in scanned)}/{len(scanned)}",
        "ocr_ms_avg": int(sum(ocr_ms) / len(ocr_ms)) if ocr_ms else 0,
        "tokens_in": in_tok, "tokens_out": out_tok, "cost_usd_total": float(round(cost, 4)),
        "cost_usd_per_item": float(round(cost / n, 5)) if n else 0,
        "latency_ms_p50": sorted(r["latency_ms"] for r in rows)[n // 2],
    }
    OUT.mkdir(exist_ok=True)
    (OUT / f"{args.provider}.json").write_text(json.dumps({"summary": summary, "rows": rows}, indent=1, default=str))
    print(json.dumps(summary, indent=1))
    misses = [r for r in rows if not (r["category_ok"] and r["fields_ok"] and r["decision_ok"])]
    for r in misses[:12]:
        print(f"  miss {r['id']}: {r['truth_category']}->{r['category']} decision {r['truth_decision']}->{r['decision']} fields {r['fields']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
