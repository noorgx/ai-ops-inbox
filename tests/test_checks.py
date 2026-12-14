from decimal import Decimal as D

from app.checks import verdict
from app.schemas import Category, Decision, Extraction, Invoice, Lead, LineItem, Order


def inv(**kw):
    base = {"vendor": "Northwind", "invoice_number": "INV-1", "currency": "USD",
                "line_items": [LineItem(description="Paper", quantity=D(2), unit_price=D("24.50"), amount=D("49.00"))],
                "subtotal": D("49.00"), "tax": D("3.92"), "total": D("52.92")}
    base.update(kw)
    return Extraction(category=Category.invoice, summary="s", invoice=Invoice(**base))


def test_clean_invoice_goes_straight_through():
    assert verdict(inv()).decision == Decision.auto


def test_total_mismatch_goes_to_review():
    v = verdict(inv(total=D("62.92")))
    assert v.decision == Decision.review and any("!= total" in r for r in v.reasons)


def test_line_arithmetic_is_checked():
    bad = [LineItem(description="Paper", quantity=D(2), unit_price=D("24.50"), amount=D("50.00"))]
    v = verdict(inv(line_items=bad, subtotal=D("50.00"), total=D("53.92")))
    assert v.decision == Decision.review and any("line 1" in r for r in v.reasons)


def test_large_invoice_needs_approval():
    li = [LineItem(description="Rack", quantity=D(1), unit_price=D(12800), amount=D(12800))]
    v = verdict(inv(line_items=li, subtotal=D(12800), tax=D(1024), total=D(13824)))
    assert v.decision == Decision.review and any("over 10,000" in r for r in v.reasons)


def test_model_uncertainty_sends_to_review():
    x = inv()
    x.uncertain_fields = ["invoice_number"]
    assert verdict(x).decision == Decision.review


def test_spam_is_discarded_and_support_reviewed():
    assert verdict(Extraction(category=Category.spam, summary="s")).decision == Decision.discard
    assert verdict(Extraction(category=Category.support, summary="s")).decision == Decision.review


def test_lead_needs_a_way_to_reply():
    no_contact = Extraction(category=Category.lead, summary="s", lead=Lead(name="Maya", interest="demo"))
    ok = Extraction(category=Category.lead, summary="s", lead=Lead(name="Maya", email="maya@x.example.test", interest="demo"))
    assert verdict(no_contact).decision == Decision.review
    assert verdict(ok).decision == Decision.auto


def test_order_without_items_is_reviewed():
    o = Extraction(category=Category.order, summary="s", order=Order(customer="Tom", items=[]))
    assert verdict(o).decision == Decision.review
