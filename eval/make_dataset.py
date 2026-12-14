"""Seeded synthetic inbox with ground truth: emails, web forms, text PDFs and scanned invoices.

Fictional companies and example.test addresses only. Some items are wrong on purpose (bad totals, missing
contact details, big amounts) so the review path is measured, not only the happy path.
"""
from __future__ import annotations

import json
import random
from decimal import Decimal
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

OUT = Path(__file__).resolve().parent / "data"
rng = random.Random(20261214)
VENDORS = ["Northwind Paper Co", "Blue Harbor Logistics", "Kestrel Office Supply", "Acorn Cleaning Services", "Meridian IT Parts"]
PRODUCTS = [("A4 copy paper, box", "24.50"), ("Toner cartridge 85A", "59.90"), ("Desk chair", "189.00"), ("USB-C dock", "129.00"),
            ("Cleaning visit", "140.00"), ("Pallet delivery", "75.00"), ("Monitor 27in", "249.00"), ("Coffee beans 1kg", "18.50")]
PEOPLE = [("Maya Chen", "Brightline Studio"), ("Omar Haddad", "Haddad & Sons"), ("Lena Fischer", "Fischer Dental"),
          ("Diego Ruiz", "Ruiz Construction"), ("Priya Nair", "Lotus Yoga"), ("Tom Becker", "Becker Bikes"), ("Aisha Bello", "Bello Foods")]


def money(x: Decimal) -> str:
    return f"{x:,.2f}"


def invoice_case(i: int, kind: str) -> dict:
    vendor = rng.choice(VENDORS)
    lines = []
    for desc, price in rng.sample(PRODUCTS, rng.randint(1, 4)):
        q = rng.randint(1, 12)
        p = Decimal(price)
        lines.append((desc, q, p, p * q))
    if kind == "big":
        lines = [("Server rack install", 1, Decimal("12800.00"), Decimal("12800.00"))]
    subtotal = sum(a for *_, a in lines)
    tax = (subtotal * Decimal("0.08")).quantize(Decimal("0.01"))
    total = subtotal + tax
    printed_total = total + Decimal("10.00") if kind == "wrong_total" else total
    number = f"INV-{2026}{i:04d}"
    text = [f"{vendor}", "INVOICE", f"Invoice No: {number}", f"Invoice date: 2026-12-{rng.randint(1, 12):02d}",
            f"Due date: 2027-01-{rng.randint(10, 28):02d}", "Bill to: Acme Operations LLC", "",
            "Description            Qty   Unit price   Amount"]
    text += [f"{d}  {q}  {money(p)}  {money(a)}" for d, q, p, a in lines]
    text += ["", f"Subtotal: {money(subtotal)}", f"Tax (8%): {money(tax)}", f"Total: {money(printed_total)}", "Currency: USD"]
    decision = "auto" if kind in ("clean", "scan") else "review"
    return {"text": text, "truth": {"category": "invoice", "vendor": vendor, "invoice_number": number,
                                    "total": str(printed_total), "decision": decision}}


def write_pdf(path: Path, lines: list[str]) -> None:
    c = canvas.Canvas(str(path), pagesize=A4)
    y = 800
    for line in lines:
        c.drawString(50, y, line)
        y -= 18
    c.save()


def write_scan(path: Path, lines: list[str]) -> None:
    img = Image.new("L", (1240, 1754), 255)
    draw = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("DejaVuSans.ttf", 26)
    except OSError:
        font = ImageFont.load_default(size=26)
    y = 80
    for line in lines:
        draw.text((80, y), line, fill=0, font=font)
        y += 40
    img = img.rotate(rng.uniform(-1.5, 1.5), expand=False, fillcolor=255).filter(ImageFilter.GaussianBlur(0.6))
    noise = Image.effect_noise(img.size, 18).point(lambda v: 255 if v > 120 else 0)
    img = Image.composite(img, noise.convert("L"), Image.new("L", img.size, 235))
    img.save(path)


def main() -> None:
    files = OUT / "files"
    files.mkdir(parents=True, exist_ok=True)
    items = []
    kinds = ["clean"] * 8 + ["scan"] * 6 + ["wrong_total"] * 3 + ["big"] * 2
    for i, kind in enumerate(kinds):
        case = invoice_case(i, kind)
        ext = "png" if kind == "scan" else "pdf"
        name = f"invoice-{i:02d}.{ext}"
        (write_scan if kind == "scan" else write_pdf)(files / name, case["text"])
        items.append({"id": f"inv-{i:02d}", "source": "email", "sender": f"billing@{case['truth']['vendor'].split()[0].lower()}.example.test",
                      "subject": f"Invoice {case['truth']['invoice_number']}", "body": "Please find our invoice attached.",
                      "attachments": [name], "truth": case["truth"]})
    for i in range(10):
        name, company = rng.choice(PEOPLE)
        picks = rng.sample(PRODUCTS[:4] + PRODUCTS[6:], rng.randint(1, 3))
        body = "Hi,\n\nPlease send us the following:\n" + "\n".join(f"{rng.randint(2, 20)} x {d}" for d, _ in picks)
        body += f"\n\nDeliver to 12 Market St, Springfield by 2027-01-{rng.randint(5, 25):02d}.\nPO {company[:3].upper()}-{i:03d}\n\nThanks,\n{name}, {company}"
        items.append({"id": f"ord-{i:02d}", "source": "email", "sender": f"{name} <{name.split()[0].lower()}@{company.split()[0].lower()}.example.test>",
                      "subject": "Purchase order", "body": body, "attachments": [],
                      "truth": {"category": "order", "items": len(picks), "decision": "auto"}})
    for i in range(10):
        name, company = rng.choice(PEOPLE)
        no_contact = i in (3, 7)
        email = None if no_contact else f"{name.split()[0].lower()}@{company.split()[0].lower()}.example.test"
        body = (f"Name: {name}\nCompany: {company}\n" + (f"Email: {email}\n" if email else "")
                + f"Message: We are {rng.randint(5, 80)} people and want a demo of your {rng.choice(['inventory', 'billing', 'scheduling'])} product. Budget around ${rng.randint(2, 30)}k per year.")
        items.append({"id": f"lead-{i:02d}", "source": "form", "sender": "website form", "subject": "Contact form: demo request",
                      "body": body, "attachments": [],
                      "truth": {"category": "lead", "email": email, "company": company, "decision": "review" if no_contact else "auto"}})
    for i in range(6):
        name, company = rng.choice(PEOPLE)
        issue = rng.choice(["The dock we bought stopped charging the laptop.", "Your last delivery was missing two boxes.",
                            "I was charged twice for order 4471.", "How do I reset the admin password?"])
        items.append({"id": f"sup-{i:02d}", "source": "email", "sender": f"{name} <{name.split()[0].lower()}@example.test>",
                      "subject": "Problem", "body": f"Hello,\n{issue}\nCan you help?\n{name}", "attachments": [],
                      "truth": {"category": "support", "decision": "review"}})
    for i in range(5):
        body = rng.choice(["Congratulations! You are our lucky winner, claim your prize now.",
                           "Your mailbox is full. Verify your account here to keep receiving email.",
                           "Boost your SEO ranking 300% in 7 days. Reply now for a free audit!",
                           "Exclusive crypto presale, act now before it closes."])
        items.append({"id": f"spam-{i:02d}", "source": "email", "sender": f"promo{i}@bulk.example.test", "subject": "Important",
                      "body": body, "attachments": [], "truth": {"category": "spam", "decision": "discard"}})
    (OUT / "items.json").write_text(json.dumps(items, indent=1))
    counts = {}
    for it in items:
        counts[it["truth"]["category"]] = counts.get(it["truth"]["category"], 0) + 1
    print(f"{len(items)} items: {counts}; review expected for {sum(it['truth']['decision'] == 'review' for it in items)}")


if __name__ == "__main__":
    main()
