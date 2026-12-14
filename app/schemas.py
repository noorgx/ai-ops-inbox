"""One extraction schema for every provider (Claude, OpenAI, rules). Pydantic doubles as the structured-output format."""
from __future__ import annotations

from datetime import date
from decimal import Decimal
from enum import StrEnum

from pydantic import BaseModel, Field


class Category(StrEnum):
    invoice = "invoice"
    order = "order"
    lead = "lead"
    support = "support"
    spam = "spam"
    other = "other"


class LineItem(BaseModel):
    description: str
    quantity: Decimal
    unit_price: Decimal
    amount: Decimal


class Invoice(BaseModel):
    vendor: str
    invoice_number: str
    invoice_date: date | None = None
    due_date: date | None = None
    currency: str = Field(description="ISO 4217 code, e.g. USD")
    line_items: list[LineItem]
    subtotal: Decimal
    tax: Decimal
    total: Decimal
    po_number: str | None = None


class Order(BaseModel):
    customer: str
    customer_email: str | None = None
    order_reference: str | None = None
    items: list[LineItem]
    requested_delivery: date | None = None
    shipping_address: str | None = None


class Lead(BaseModel):
    name: str
    email: str | None = None
    company: str | None = None
    phone: str | None = None
    interest: str = Field(description="what they want, in a few words")
    budget: str | None = None


class Extraction(BaseModel):
    """What the model returns for one inbox item."""
    category: Category
    summary: str = Field(description="one sentence for the person reviewing")
    invoice: Invoice | None = None
    order: Order | None = None
    lead: Lead | None = None
    uncertain_fields: list[str] = Field(default_factory=list,
                                        description="fields that were unreadable, ambiguous or guessed")


class Decision(StrEnum):
    auto = "auto"        # checks passed: route without a person
    review = "review"    # a person approves, edits or rejects
    discard = "discard"  # spam


class Verdict(BaseModel):
    decision: Decision
    reasons: list[str]
