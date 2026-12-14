"""Extraction providers behind one interface: Claude (default), OpenAI, and a rules baseline that needs no key.

Claude: messages.parse with the Pydantic Extraction model as structured output (Opus 5.5, low effort,
server-side fallback on refusal). OpenAI: responses.parse with the same model. Rules: regexes, the comparison point.
"""
from __future__ import annotations

import os
import re
import time
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from typing import Protocol

from .schemas import Category, Extraction, Invoice, Lead, LineItem, Order

SYSTEM = """You sort a company's operations inbox. For each item decide the category and extract the fields.
- invoice: a bill from a supplier. Copy amounts exactly as printed; do not fix arithmetic.
- order: a customer asking to buy specific items.
- lead: a prospect asking about buying or a demo.
- support: a customer with a problem or question about something they have.
- spam: unsolicited marketing or phishing. other: anything else.
Fill only the block that matches the category. Put any field you could not read clearly, had to guess or
found ambiguous in uncertain_fields. Never invent values: leave optional fields empty instead."""


@dataclass
class InboxItem:
    source: str            # email | form | upload
    subject: str = ""
    sender: str = ""
    body: str = ""
    attachments_text: list[str] = field(default_factory=list)  # text after PDF parsing or OCR

    def as_prompt(self) -> str:
        parts = [f"Source: {self.source}", f"From: {self.sender}", f"Subject: {self.subject}", "", self.body]
        for i, text in enumerate(self.attachments_text, 1):
            parts += ["", f"--- Attachment {i} (text from PDF or OCR) ---", text]
        return "\n".join(parts)


@dataclass
class Result:
    extraction: Extraction
    provider: str
    model: str
    input_tokens: int = 0
    output_tokens: int = 0
    latency_ms: int = 0


class Refused(Exception):
    """The model declined; the item goes to review with the reason."""


class Provider(Protocol):
    name: str

    def extract(self, item: InboxItem) -> Result: ...


class ClaudeProvider:
    name = "claude"
    model = "claude-opus-5-5"

    def __init__(self, client=None):
        import anthropic
        self.client = client or anthropic.Anthropic()

    def extract(self, item: InboxItem) -> Result:
        started = time.monotonic()
        response = self.client.beta.messages.parse(
            model=self.model,
            max_tokens=4096,
            system=SYSTEM,
            messages=[{"role": "user", "content": item.as_prompt()}],
            output_format=Extraction,
            output_config={"effort": "low"},
            # Opus 5.5 can decline (stop_reason "refusal"); let the API re-run on another model in the same call.
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
        )
        if response.stop_reason == "refusal":
            raise Refused("model declined to process this item")
        return Result(response.parsed_output, self.name, response.model, response.usage.input_tokens,
                      response.usage.output_tokens, int((time.monotonic() - started) * 1000))


class OpenAIProvider:
    name = "openai"

    def __init__(self, client=None, model: str | None = None):
        import openai
        self.client = client or openai.OpenAI()
        # No default: pick a current model that supports structured outputs and set OPENAI_MODEL.
        self.model = model or os.environ["OPENAI_MODEL"]

    def extract(self, item: InboxItem) -> Result:
        started = time.monotonic()
        response = self.client.responses.parse(model=self.model, instructions=SYSTEM, input=item.as_prompt(),
                                               text_format=Extraction)
        if response.output_parsed is None:
            raise Refused("no parsed output (refusal or empty)")
        usage = response.usage
        return Result(response.output_parsed, self.name, self.model, usage.input_tokens if usage else 0,
                      usage.output_tokens if usage else 0, int((time.monotonic() - started) * 1000))


class RulesProvider:
    """Keyword and regex baseline: no model, no cost. Shows what the LLM has to beat."""
    name = "rules"
    model = "regex-v1"
    MONEY = r"([0-9][0-9,]*\.[0-9]{2})"

    def _num(self, text: str, label: str) -> Decimal | None:
        # (?<![a-z]) so "total" does not match inside "Subtotal".
        m = re.search(rf"(?<![a-z]){label}\s*(?:\([^)]*\))?\s*[:\-]?\s*\$?\s*{self.MONEY}", text, re.IGNORECASE)
        try:
            return Decimal(m.group(1).replace(",", "")) if m else None
        except InvalidOperation:
            return None

    def extract(self, item: InboxItem) -> Result:
        text = item.as_prompt()
        low = text.lower()
        email = re.search(r"[\w.+-]+@[\w-]+\.[\w.]+", item.body)
        if re.search(r"unsubscribe|winner|crypto|act now|verify your account", low):
            x = Extraction(category=Category.spam, summary="spam keywords")
        elif "invoice" in low and (total := self._num(text, "total")) is not None:
            subtotal = self._num(text, "subtotal") or total
            tax = self._num(text, "tax") or Decimal(0)
            number = re.search(r"invoice\s*(?:no\.?|number|#)\s*[:\-]?\s*([A-Z0-9\-]+)", text, re.IGNORECASE)
            items = [LineItem(description=d.strip(), quantity=Decimal(q), unit_price=Decimal(u.replace(",", "")),
                              amount=Decimal(a.replace(",", "")))
                     for d, q, u, a in re.findall(rf"^(.+?)\s+(\d+)\s+{self.MONEY}\s+{self.MONEY}\s*$", text, re.MULTILINE)]
            x = Extraction(category=Category.invoice, summary="invoice (rules)", invoice=Invoice(
                vendor=item.sender.split("<")[0].strip() or "unknown", invoice_number=number.group(1) if number else "",
                currency="USD", line_items=items, subtotal=subtotal, tax=tax, total=total),
                uncertain_fields=[] if number and items else ["invoice_number" if not number else "line_items"])
        elif re.search(r"\b(order|purchase|po)\b", low) and re.search(r"\b\d+\s*(x|units|pcs|boxes)\b", low):
            items = [LineItem(description=d.strip(), quantity=Decimal(q), unit_price=Decimal(0), amount=Decimal(0))
                     for q, d in re.findall(r"(\d+)\s*(?:x|units of|pcs of|boxes of)\s+([^\n,.]+)", item.body, re.IGNORECASE)]
            x = Extraction(category=Category.order, summary="order (rules)", order=Order(
                customer=item.sender.split("<")[0].strip() or "unknown", customer_email=email.group(0) if email else None,
                items=items), uncertain_fields=["unit_price"])
        elif re.search(r"demo|pricing|quote|interested", low):
            x = Extraction(category=Category.lead, summary="lead (rules)", lead=Lead(
                name=item.sender.split("<")[0].strip() or "unknown", email=email.group(0) if email else None,
                interest=item.subject or "unknown"))
        elif re.search(r"not working|broken|error|refund|help", low):
            x = Extraction(category=Category.support, summary="support (rules)")
        else:
            x = Extraction(category=Category.other, summary="no rule matched")
        return Result(x, self.name, self.model)


def from_env() -> Provider:
    choice = os.environ.get("EXTRACTOR", "auto")
    if choice == "claude" or (choice == "auto" and os.environ.get("ANTHROPIC_API_KEY")):
        return ClaudeProvider()
    if choice == "openai" or (choice == "auto" and os.environ.get("OPENAI_API_KEY")):
        return OpenAIProvider()
    return RulesProvider()
