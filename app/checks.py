"""Turn an extraction into a routing decision with checks a person would make, not the model's self-confidence.

An item goes straight through only when the data is complete and consistent; anything else goes to review.
"""
from __future__ import annotations

import re
from decimal import Decimal

from .schemas import Category, Decision, Extraction, Verdict

EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
CENT = Decimal("0.01")


def _money_ok(a: Decimal, b: Decimal) -> bool:
    return abs(a - b) <= CENT


def verdict(x: Extraction) -> Verdict:
    reasons: list[str] = []
    if x.category == Category.spam:
        return Verdict(decision=Decision.discard, reasons=["classified as spam"])
    if x.uncertain_fields:
        reasons.append("model unsure about: " + ", ".join(x.uncertain_fields))
    if x.category == Category.invoice:
        inv = x.invoice
        if inv is None:
            reasons.append("invoice fields missing")
        else:
            if not inv.line_items:
                reasons.append("no line items")
            for i, li in enumerate(inv.line_items):
                if not _money_ok(li.quantity * li.unit_price, li.amount):
                    reasons.append(f"line {i + 1}: {li.quantity} x {li.unit_price} != {li.amount}")
            if inv.line_items and not _money_ok(sum((li.amount for li in inv.line_items), Decimal(0)), inv.subtotal):
                reasons.append(f"line items do not add up to subtotal {inv.subtotal}")
            if not _money_ok(inv.subtotal + inv.tax, inv.total):
                reasons.append(f"subtotal {inv.subtotal} + tax {inv.tax} != total {inv.total}")
            if inv.due_date and inv.invoice_date and inv.due_date < inv.invoice_date:
                reasons.append("due date before invoice date")
            if inv.total > Decimal(10000):
                reasons.append("total over 10,000: needs approval")
    elif x.category == Category.order:
        o = x.order
        if o is None or not o.items:
            reasons.append("order without items")
        elif o.customer_email and not EMAIL.match(o.customer_email):
            reasons.append("customer email invalid")
    elif x.category == Category.lead:
        ld = x.lead
        if ld is None:
            reasons.append("lead fields missing")
        elif not (ld.email or ld.phone):
            reasons.append("lead has no email or phone")
        elif ld.email and not EMAIL.match(ld.email):
            reasons.append("lead email invalid")
    elif x.category in (Category.support, Category.other):
        reasons.append(f"{x.category.value}: routed to a person by policy")
    return Verdict(decision=Decision.review if reasons else Decision.auto, reasons=reasons or ["all checks passed"])
