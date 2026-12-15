from types import SimpleNamespace as NS

import requests

from app.airtable import AirtableSink


class FakeTable:
    def __init__(self, log, name):
        self.log, self.name = log, name

    def create(self, fields, typecast=False):
        self.log.append((self.name, fields, typecast))
        return {"id": "rec123"}


def sink():
    log = []
    s = AirtableSink(api=NS(table=lambda base, name: FakeTable(log, name)))
    s.base = "appTEST"
    return s, log


def test_invoice_is_mirrored_with_mapped_fields():
    s, log = sink()
    x = {"category": "invoice", "invoice": {"vendor": "Northwind", "invoice_number": "INV-1", "currency": "USD",
                                             "total": "52.92", "line_items": [{}], "invoice_date": None}}
    assert s.push(9, x) == "rec123"
    table, fields, typecast = log[0]
    assert table == "Invoices" and fields["Total"] == 52.92 and fields["Item"] == 9 and typecast
    assert "Invoice date" not in fields  # empty values are not sent


def test_disabled_without_credentials(monkeypatch):
    monkeypatch.delenv("AIRTABLE_TOKEN", raising=False)
    assert AirtableSink().enabled is False


def test_failure_is_swallowed_postgres_stays_the_record():
    s = AirtableSink(api=NS(table=lambda b, n: NS(create=lambda *a, **k: (_ for _ in ()).throw(requests.HTTPError("422 Unprocessable")))))
    s.base = "appTEST"
    assert s.push(1, {"category": "lead", "lead": {"name": "Maya", "interest": "demo"}}) is None
