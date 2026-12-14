"""Provider request shapes against fake clients: no network, no cost."""
from types import SimpleNamespace as NS

import pytest

from app.providers import ClaudeProvider, InboxItem, OpenAIProvider, Refused, RulesProvider
from app.schemas import Category, Extraction

ITEM = InboxItem(source="email", subject="Invoice INV-7", sender="billing@x.example.test", body="See attached.",
                 attachments_text=["INVOICE\nInvoice No: INV-7\nSubtotal: 10.00\nTax: 0.80\nTotal: 10.80"])


class FakeAnthropic:
    def __init__(self, stop="end_turn", parsed=None):
        self.calls = []
        self.response = NS(stop_reason=stop, parsed_output=parsed or Extraction(category=Category.other, summary="x"),
                           model="claude-opus-5-5", usage=NS(input_tokens=812, output_tokens=95))
        self.beta = NS(messages=NS(parse=self._parse))

    def _parse(self, **kw):
        self.calls.append(kw)
        return self.response


def test_claude_request_uses_structured_output_low_effort_and_fallback():
    fake = FakeAnthropic()
    r = ClaudeProvider(client=fake).extract(ITEM)
    kw = fake.calls[0]
    assert kw["model"] == "claude-opus-5-5"
    assert kw["output_format"] is Extraction
    assert kw["output_config"] == {"effort": "low"}
    assert kw["fallbacks"] == "default" and "server-side-fallback-2026-07-01" in kw["betas"]
    assert "thinking" not in kw and "temperature" not in kw
    assert "Attachment 1" in kw["messages"][0]["content"]
    assert (r.input_tokens, r.output_tokens, r.provider) == (812, 95, "claude")


def test_claude_refusal_raises():
    with pytest.raises(Refused):
        ClaudeProvider(client=FakeAnthropic(stop="refusal")).extract(ITEM)


def test_openai_adapter_uses_responses_parse(monkeypatch):
    calls = []

    def parse(**kw):
        calls.append(kw)
        return NS(output_parsed=Extraction(category=Category.lead, summary="x"), usage=NS(input_tokens=5, output_tokens=6))
    fake = NS(responses=NS(parse=parse))
    r = OpenAIProvider(client=fake, model="test-model").extract(ITEM)
    assert calls[0]["text_format"] is Extraction and calls[0]["model"] == "test-model"
    assert r.extraction.category == Category.lead


def test_openai_needs_an_explicit_model(monkeypatch):
    monkeypatch.delenv("OPENAI_MODEL", raising=False)
    with pytest.raises(KeyError):
        OpenAIProvider(client=NS())


def test_rules_reads_invoice_totals_not_subtotals():
    x = RulesProvider().extract(ITEM).extraction
    assert x.category == Category.invoice and str(x.invoice.total) == "10.80" and str(x.invoice.subtotal) == "10.00"
