"""Writes docs/diagrams/architecture.drawio (9 pages). Run: python scripts/generate_diagrams.py
Export: draw.io -x -f png -p <page, from 1> -o docs/diagrams/<n>.png docs/diagrams/architecture.drawio
"""

import pathlib
from xml.sax.saxutils import escape

OUT = pathlib.Path(__file__).resolve().parent.parent / "docs" / "diagrams" / "architecture.drawio"

# One color meaning on every page
OURS = "#1971C2"  # built in this repo
EXT = "#E8590C"  # outside systems and people's tools
DATA = "#2B8A3E"  # data stores, queues, caches
INFRA = "#495057"  # hosting, CI, network
RED = "#C92A2A"  # failure path
GREY = "#868E96"
FILL = {OURS: "#E7F5FF", EXT: "#FFF4E6", DATA: "#EBFBEE", INFRA: "#F1F3F5", RED: "#FFF5F5"}

# AWS architecture icon colors (official categories)
AWS_COMPUTE = "#ED7100"
AWS_DB = "#C925D1"
AWS_STORAGE = "#7AA116"
AWS_NET = "#8C4FFF"
AWS_SEC = "#DD344C"
AWS_MGMT = "#E7157B"
AWS_APP = "#E7157B"


class Page:
    def __init__(self, key, name, w=1500, h=900):
        self.key, self.name, self.w, self.h = key, name, w, h
        self.cells, self.n = [], 1

    def id(self):
        self.n += 1
        return f"{self.key}{self.n}"

    def add(self, style, value="", x=0, y=0, w=120, h=60, parent="1", edge=False, src=None, tgt=None, points=None):
        cid = self.id()
        a = f'id="{cid}" value="{escape(value, {chr(34): "&quot;"})}" style="{style}" parent="{parent}"'
        if edge:
            a += ' edge="1"' + (f' source="{src}"' if src else "") + (f' target="{tgt}"' if tgt else "")
            pts = ""
            if points:
                pts = '<Array as="points">' + "".join(f'<mxPoint x="{px}" y="{py}"/>' for px, py in points) + "</Array>"
            geo = f'<mxGeometry relative="1" as="geometry">{pts}</mxGeometry>'
        else:
            a += ' vertex="1"'
            geo = f'<mxGeometry x="{x}" y="{y}" width="{w}" height="{h}" as="geometry"/>'
        self.cells.append(f"<mxCell {a}>{geo}</mxCell>")
        return cid

    def title(self, text, sub=""):
        self.add("text;html=1;fontSize=20;fontStyle=1;align=left;verticalAlign=middle;", text, 40, 16, 1000, 32)
        if sub:
            self.add("text;html=1;fontSize=12;fontColor=#495057;align=left;verticalAlign=middle;", sub, 40, 46, 1300, 22)

    def box(self, label, x, y, w, h, color, bold=False, size=12):
        return self.add(
            f"rounded=1;arcSize=8;html=1;whiteSpace=wrap;fillColor={FILL.get(color, '#FFFFFF')};strokeColor={color};"
            f"strokeWidth=1.5;fontSize={size};{'fontStyle=1;' if bold else ''}",
            label, x, y, w, h,
        )

    def db(self, label, x, y, w=120, h=74, color=DATA):
        return self.add(
            f"shape=cylinder3;boundedLbl=1;backgroundOutline=1;size=10;html=1;whiteSpace=wrap;fillColor={FILL[color]};"
            f"strokeColor={color};strokeWidth=1.5;fontSize=11;",
            label, x, y, w, h,
        )

    def queue(self, label, x, y, w=150, h=48):
        return self.add(
            f"shape=mxgraph.basic.layered_rect;dx=8;html=1;whiteSpace=wrap;fillColor={FILL[DATA]};strokeColor={DATA};"
            "strokeWidth=1.5;fontSize=11;",
            label, x, y, w, h,
        )

    def redis(self, label, x, y, size=54):
        # Official Redis logo shape from the draw.io "mscae" / "cisco" set is not stable; use the AWS ElastiCache icon.
        return self.aws("elasticache_for_redis", label, x, y, AWS_DB, size)

    def group(self, label, x, y, w, h, color, dashed=True):
        return self.add(
            f"rounded=1;arcSize=3;html=1;fillColor=none;{'dashed=1;' if dashed else ''}strokeColor={color};strokeWidth=2;"
            f"verticalAlign=top;align=left;spacingLeft=10;spacingTop=4;fontStyle=1;fontColor={color};fontSize=12;",
            label, x, y, w, h,
        )

    def aws_group(self, kind, label, x, y, w, h, stroke, dashed=False):
        icons = {"cloud": "group_aws_cloud_alt", "region": "group_region", "vpc": "group_vpc2",
                 "public": "group_security_group", "private": "group_security_group", "az": None}
        icon = icons.get(kind)
        style = (
            f"points=[];outlineConnect=0;html=1;whiteSpace=wrap;fontSize=12;fontStyle=1;container=1;collapsible=0;"
            f"recursiveResize=0;shape=mxgraph.aws4.group;grIcon=mxgraph.aws4.{icon};strokeColor={stroke};fillColor=none;"
            f"verticalAlign=top;align=left;spacingLeft=30;fontColor={stroke};{'dashed=1;' if dashed else 'dashed=0;'}"
            if icon else
            f"rounded=0;html=1;fillColor=none;dashed=1;strokeColor={stroke};verticalAlign=top;align=center;fontColor={stroke};fontSize=12;fontStyle=1;"
        )
        return self.add(style, label, x, y, w, h)

    def aws(self, res, label, x, y, color, size=54):
        return self.add(
            f"sketch=0;outlineConnect=0;fontColor=#232F3E;gradientColor=none;fillColor={color};strokeColor=#ffffff;dashed=0;"
            f"verticalLabelPosition=bottom;verticalAlign=top;align=center;html=1;fontSize=11;fontStyle=0;aspect=fixed;"
            f"shape=mxgraph.aws4.resourceIcon;resIcon=mxgraph.aws4.{res};labelBackgroundColor=#FFFFFF;",
            label, x, y, size, size,
        )

    def person(self, label, x, y):
        return self.add(
            "shape=umlActor;verticalLabelPosition=bottom;verticalAlign=top;html=1;outlineConnect=0;fontSize=12;"
            "strokeColor=#343A40;fillColor=#FFFFFF;",
            label, x, y, 30, 56,
        )

    def arrow(self, s, t, label="", color=GREY, dashed=False, points=None, both=False):
        return self.add(
            f"edgeStyle=orthogonalEdgeStyle;rounded=1;html=1;endArrow=block;endFill=1;strokeColor={color};strokeWidth=1.5;"
            f"fontSize=10;labelBackgroundColor=#FFFFFF;{'dashed=1;' if dashed else ''}{'startArrow=block;startFill=1;' if both else ''}",
            label, edge=True, src=s, tgt=t, points=points,
        )

    def line(self, s, t, label=""):
        return self.add(f"endArrow=none;html=1;strokeColor={GREY};fontSize=10;labelBackgroundColor=#FFFFFF;", label, edge=True, src=s, tgt=t)

    def text(self, label, x, y, w=300, h=24, size=11, bold=False, color="#212529", align="left"):
        return self.add(
            f"text;html=1;whiteSpace=wrap;align={align};verticalAlign=middle;fontSize={size};fontColor={color};"
            f"{'fontStyle=1;' if bold else ''}",
            label, x, y, w, h,
        )

    def legend(self, x, y):
        self.text("Legend", x, y, 120, 20, 12, True)
        for i, (c, t) in enumerate([(OURS, "Built in this repo"), (EXT, "Outside system / user tool"),
                                    (DATA, "Data store / queue / cache"), (INFRA, "Hosting / CI / network"),
                                    (RED, "Failure path")]):
            self.add(f"rounded=1;html=1;fillColor={FILL[c]};strokeColor={c};strokeWidth=1.5;", "", x, y + 26 + i * 22, 16, 14)
            self.text(t, x + 24, y + 21 + i * 22, 190, 22, 11)

    def table(self, title, fields, x, y, color=DATA, w=240):
        h = 26 + 16 * len(fields)
        cid = self.add(
            f"swimlane;fontStyle=1;startSize=26;fillColor={FILL.get(color, '#fff')};strokeColor={color};html=1;fontSize=12;",
            title, x, y, w, h,
        )
        self.add("text;html=1;align=left;verticalAlign=top;spacingLeft=6;fontSize=10;whiteSpace=wrap;",
                 "<br>".join(fields), 0, 26, w, h - 26, parent=cid)
        return cid

    def az(self, path, label, x, y, size=50):
        return self.add(
            f"image;aspect=fixed;html=1;points=[];align=center;fontSize=11;image=img/lib/azure2/{path}.svg;"
            "verticalLabelPosition=bottom;verticalAlign=top;labelBackgroundColor=#FFFFFF;",
            label, x, y, size, size,
        )

    def phone(self, label, x, y, color=OURS):
        return self.add(
            f"shape=mxgraph.android.phone2;strokeWidth=2;html=1;fillColor={FILL[color]};strokeColor={color};"
            "verticalLabelPosition=bottom;verticalAlign=top;fontSize=11;whiteSpace=wrap;",
            label, x, y, 50, 90,
        )

    def state(self, label, x, y, color=OURS, w=150, h=50):
        return self.add(
            f"rounded=1;arcSize=30;html=1;whiteSpace=wrap;fillColor={FILL[color]};strokeColor={color};fontSize=11;",
            label, x, y, w, h,
        )

    def dot(self, x, y):
        return self.add("ellipse;html=1;fillColor=#212529;strokeColor=none;", "", x, y, 20, 20)

    def xml(self):
        edges = [c for c in self.cells if 'edge="1"' in c]
        others = [c for c in self.cells if 'edge="1"' not in c]
        body = '<mxCell id="0"/><mxCell id="1" parent="0"/>' + "".join(edges + others)
        return (
            f'<diagram id="{self.key}" name="{escape(self.name)}"><mxGraphModel dx="{self.w}" dy="{self.h}" grid="1" gridSize="10" '
            f'guides="1" tooltips="1" connect="1" arrows="1" fold="1" page="1" pageScale="1" pageWidth="{self.w}" '
            f'pageHeight="{self.h}" math="0" shadow="0"><root>{body}</root></mxGraphModel></diagram>'
        )


pages = []


def msg(p, xs, a, b, label, y, color="#212529"):
    p.add(f"endArrow=block;endFill=1;html=1;strokeColor={color};fontSize=10;labelBackgroundColor=#FFFFFF;fontColor={color};", label, edge=True)
    p.cells[-1] = p.cells[-1].replace('<mxGeometry relative="1" as="geometry"></mxGeometry>',
        f'<mxGeometry relative="1" as="geometry"><mxPoint x="{xs[a]}" y="{y}" as="sourcePoint"/><mxPoint x="{xs[b]}" y="{y}" as="targetPoint"/></mxGeometry>')


def lifelines(p, cols, top=90, gap=270, x0=60, height=760):
    xs = []
    for i, (n, c) in enumerate(cols):
        x = x0 + i * gap
        xs.append(x + 90)
        p.box(f"<b>{n}</b>", x, top, 180, 40, c)
        p.add(f"line;strokeWidth=1;direction=south;html=1;dashed=1;strokeColor={GREY};", "", x + 89, top + 40, 2, height)
    return xs


# ---------- 1. Context ----------
p = Page("ctx", "1 System context", 1400, 700)
p.title("System context (C4 level 1)", "An operations inbox that sorts, extracts and routes, with people approving the doubtful items")
cust = p.person("Customers, suppliers", 60, 170)
ops = p.person("Operations team", 60, 440)
inbox = p.box("<b>AI ops inbox</b><br>n8n connectors + FastAPI decisions,<br>OCR, checks, review queue", 330, 280, 300, 100, OURS)
mail = p.box("<b>Mailbox</b><br>Mailpit locally, Gmail adapter", 330, 120, 300, 60, EXT)
web = p.box("<b>Website form</b>", 60, 330, 160, 50, EXT)
llm = p.box("<b>Claude / OpenAI</b><br>structured outputs (billed)", 760, 140, 260, 60, EXT)
slack = p.box("<b>Slack</b><br>Approve / Reject buttons", 760, 300, 260, 60, EXT)
dest = p.box("<b>Destinations</b><br>Postgres tables, Airtable adapter", 760, 460, 260, 60, DATA)
p.arrow(cust, mail, "email + attachments")
p.arrow(web, inbox, "form")
p.arrow(mail, inbox, "poll")
p.arrow(inbox, llm, "classify + extract", dashed=True)
p.arrow(inbox, slack, "review items")
p.arrow(slack, inbox, "button click (signed)", dashed=True, points=[(890, 400), (480, 400)])
p.arrow(inbox, dest, "routed records")
p.arrow(ops, slack, "approve", points=[(300, 470), (700, 470), (700, 330)])
p.legend(1100, 450)
pages.append(p)

# ---------- 2. Containers ----------
p = Page("cnt", "2 Containers", 1600, 820)
p.title("Containers (C4 level 2)", "docker compose project 'inbox'")
mp = p.box("<b>mailpit</b> 1.35<br>SMTP :1025, API :8025", 60, 130, 230, 60, EXT)
n8 = p.box("<b>n8n</b> 3.6.4 :5678<br>Mailbox intake (every minute)<br>Contact form (webhook)", 380, 120, 280, 80, OURS)
api = p.box("<b>api</b> FastAPI :8000<br>intake, pipeline, review, /slack/actions", 380, 320, 300, 70, OURS)
ocr = p.box("Tesseract 5 + Poppler<br>(in the api image)", 760, 330, 210, 50, OURS)
db = p.db("Postgres 17<br>items, results, invoices,<br>orders, leads + n8n db", 420, 480, 220, 120)
llm = p.box("<b>Claude API</b><br>claude-opus-5-5 (default)<br>or OpenAI", 760, 120, 230, 70, EXT)
sl = p.box("<b>Slack</b> (chat.postMessage,<br>interactivity)", 1050, 320, 230, 60, EXT)
at = p.box("<b>Airtable</b> (optional)", 1050, 500, 230, 50, EXT)
p.arrow(n8, mp, "search is:unread")
p.arrow(n8, api, "POST /intake/mailpit/{id}")
p.arrow(api, mp, "fetch message, mark read", dashed=True, points=[(420, 280), (175, 280)])
p.arrow(api, ocr, "")
p.arrow(api, db, "SQL")
p.arrow(api, llm, "parse(Extraction)", dashed=True, points=[(640, 260), (875, 260)])
p.arrow(api, sl, "review messages", points=[(660, 295), (1165, 295)])
p.arrow(api, at, "", dashed=True, points=[(640, 420), (1165, 420)])
p.arrow(n8, db, "", dashed=True, points=[(620, 230), (720, 230), (720, 540), (640, 540)])
p.legend(1100, 120)
pages.append(p)

# ---------- 3. Deployment ----------
p = Page("dep", "3 Deployment", 1500, 720)
p.title("Deployment: CI and one VM")
p.group("GitHub Actions", 40, 90, 640, 560, INFRA)
steps = ["unit: ruff, checks, fake Claude/OpenAI clients, Slack signatures", "stack: compose up (Mailpit, n8n, API, Postgres)",
         "n8n-setup.sh: import + publish workflows", "e2e.py: 40 emails via SMTP, 10 forms via webhook",
         "score every decision against ground truth (min 0.70)", "API tests: idempotency, review, signed Slack",
         "rules baseline eval incl. OCR -> artifact"]
prev = None
for i, s_ in enumerate(steps):
    b = p.box(s_, 70, 130 + i * 70, 580, 46, INFRA, bold=i == 4)
    if prev:
        p.arrow(prev, b, "")
    prev = b
p.group("Client VM (2 vCPU, 4 GB)", 740, 90, 700, 380, DATA)
p.box("docker compose up -d", 770, 130, 400, 40, INFRA)
p.box("Gmail: n8n Gmail trigger (OAuth) replaces the Mailpit poll", 770, 190, 620, 40, EXT)
p.box("ANTHROPIC_API_KEY (secret store): EXTRACTOR=claude", 770, 250, 620, 40, EXT)
p.box("SLACK_BOT_TOKEN + SLACK_SIGNING_SECRET; /slack/actions behind HTTPS", 770, 310, 620, 40, EXT)
p.box("Postgres backups nightly; review page behind SSO / VPN", 770, 370, 620, 40, DATA)
pages.append(p)

# ---------- 4. Data flow ----------
p = Page("df", "4 Data flow", 1600, 700)
p.title("Data flow: one item")
src = p.box("email / form", 40, 160, 150, 50, EXT)
att = p.box("<b>attachments</b><br>PDF text layer or<br>Tesseract OCR", 240, 140, 200, 90, OURS)
ext = p.box("<b>extract</b><br>Extraction (Pydantic):<br>category, fields, uncertain_fields", 500, 140, 250, 90, OURS)
chk = p.box("<b>checks</b><br>arithmetic, dates, 10k limit,<br>contact, uncertainty", 810, 140, 240, 90, OURS)
auto = p.box("auto -> destination table", 1120, 100, 230, 50, DATA)
rev = p.box("review -> Slack + /review", 1120, 180, 230, 50, EXT)
dis = p.box("spam -> discarded", 1120, 260, 230, 50, INFRA)
db = p.db("items + results<br>(audit, tokens, latency)", 560, 340, 200, 100)
p.arrow(src, att, "")
p.arrow(att, ext, "text")
p.arrow(ext, chk, "")
p.arrow(chk, auto, "all pass")
p.arrow(chk, rev, "any fails", color=RED)
p.arrow(chk, dis, "spam")
p.arrow(rev, auto, "approved", dashed=True, points=[(1380, 205), (1380, 125)])
p.arrow(ext, db, "", dashed=True)
p.legend(80, 420)
pages.append(p)

# ---------- 5. Sequence ----------
p = Page("seq", "5 Sequence", 1650, 900)
p.title("Sequence: an invoice email with a wrong total", "Normal path in black, review and failure paths in red")
xs = lifelines(p, [("Mailbox", EXT), ("n8n", OURS), ("API", OURS), ("Claude", EXT), ("Postgres", DATA), ("Slack", EXT)])
msg(p, xs, 1, 0, "every minute: search is:unread", 160)
msg(p, xs, 1, 2, "POST /intake/mailpit/{id} (retry x3)", 200)
msg(p, xs, 2, 0, "fetch message + PDF, mark read", 240)
msg(p, xs, 2, 4, "INSERT item (unique source, external_id)", 280)
msg(p, xs, 2, 3, "parse(Extraction), effort low", 320)
msg(p, xs, 3, 2, "invoice: subtotal 49.00, tax 3.92, total 62.92", 360)
p.add(f"rounded=1;arcSize=4;html=1;whiteSpace=wrap;fillColor=none;strokeColor={RED};strokeWidth=1.5;fontSize=12;align=left;verticalAlign=top;spacingLeft=12;spacingTop=6;",
      "<b>alt: checks fail</b>", 40, 400, 1560, 440)
p.text("check: 49.00 + 3.92 != 62.92 -> review", xs[2] - 60, 440, 400, 22, 10, color=RED)
msg(p, xs, 2, 4, "result: review, reasons", 480, RED)
msg(p, xs, 2, 5, "Block Kit message: Approve / Reject", 520, RED)
msg(p, xs, 5, 2, "POST /slack/actions (signed)", 570, RED)
p.text("verify signing secret + timestamp; forged -> 401", xs[2] - 60, 585, 450, 22, 10, color=RED)
msg(p, xs, 2, 4, "approved -> INSERT invoices (or rejected)", 630, RED)
msg(p, xs, 3, 2, "refusal (stop_reason)", 690, RED)
p.text("server-side fallback tries another model; still refused -> review with the reason", xs[2] - 60, 705, 700, 22, 10, color=RED)
msg(p, xs, 1, 2, "same message again (n8n retry)", 760, RED)
p.text("unique (source, external_id): returns the existing item, nothing repeated", xs[2] - 60, 775, 700, 22, 10, color=RED)
pages.append(p)

# ---------- 6. Use cases ----------
p = Page("uc", "6 Use cases", 1400, 700)
p.title("Use cases")
ops = p.person("Operations", 80, 260)
eng = p.person("Automation engineer", 1250, 300)
p.group("AI ops inbox", 260, 90, 900, 560, OURS)
items = [("Approve or reject in Slack", 290, 120), ("Work the review page", 290, 200), ("See invoices, orders, leads booked", 290, 280),
         ("Find why an item was held", 290, 360), ("Read a scanned invoice", 290, 440), ("Discard spam without looking", 290, 520),
         ("Measure accuracy and cost per item", 740, 180), ("Change a check or the prompt safely", 740, 280),
         ("Add a channel in n8n", 740, 380), ("Switch Claude / OpenAI / rules", 740, 480)]
els = [p.add(f"ellipse;html=1;whiteSpace=wrap;fillColor={FILL[OURS]};strokeColor={OURS};fontSize=11;", t, x, y, 380, 56) for t, x, y in items]
for i in range(6):
    p.line(ops, els[i])
for i in range(6, 10):
    p.line(eng, els[i])
pages.append(p)

# ---------- 7. Modules ----------
p = Page("mod", "7 Modules", 1500, 760)
p.title("Modules")
m = p.table("app.main (FastAPI)", ["/items, /intake/mailpit/{id}, /forms/contact", "/review, /review/{id}/{action}", "/slack/actions, /stats, /health"], 60, 110, OURS, 380)
pl = p.table("app.pipeline", ["process(): OCR, extract, verdict, route", "review(): approve once"], 60, 300, OURS, 380)
pr = p.table("app.providers", ["ClaudeProvider (beta.messages.parse)", "OpenAIProvider (responses.parse)", "RulesProvider (baseline)"], 520, 110, EXT, 340)
ch = p.table("app.checks.verdict", ["auto | review | discard + reasons"], 520, 300, OURS, 340)
sc = p.table("app.schemas", ["Extraction, Invoice, Order, Lead, LineItem"], 520, 440, OURS, 340)
oc = p.table("app.ocr", ["pypdf, pdf2image, pytesseract"], 940, 110, OURS, 300)
sl = p.table("app.slack", ["review_blocks, Notifier", "parse_action (signature)"], 940, 260, EXT, 300)
dbm = p.table("app.db", ["insert_item (idempotent)", "save_result, route"], 940, 410, DATA, 300)
ev = p.table("eval/", ["make_dataset.py (50 labeled)", "run_eval.py (accuracy, unsafe, cost)"], 60, 480, INFRA, 380)
for a, b in [(m, pl), (pl, pr), (pl, ch), (pl, oc), (pl, sl), (pl, dbm), (pr, sc), (ev, pr)]:
    p.arrow(a, b, "")
pages.append(p)

# ---------- 8. ERD ----------
p = Page("erd", "8 ERD", 1500, 650)
p.title("Inbox database")
it = p.table("items", ["<b>id</b>", "source, <b>external_id</b> (unique with source)", "sender, subject, body", "attachments jsonb (name, method, chars)", "received_at"], 60, 110, DATA, 330)
rs = p.table("results", ["<b>item_id</b>", "provider, model, category", "extraction jsonb", "decision, reasons", "tokens in/out, latency_ms", "status, reviewed_by, reviewed_at"], 500, 110, DATA, 320)
iv = p.table("invoices", ["<b>item_id</b>", "vendor, invoice_number (unique pair)", "dates, currency, subtotal, tax, total", "line_items jsonb"], 940, 60, OURS, 320)
od = p.table("orders", ["<b>item_id</b>", "customer, email, reference, items jsonb"], 940, 260, OURS, 320)
ld = p.table("leads", ["<b>item_id</b>", "name, email, company, phone, interest, budget"], 940, 400, OURS, 320)
rel = f"edgeStyle=entityRelationEdgeStyle;html=1;endArrow=ERmandOne;startArrow=ERzeroToOne;strokeColor={GREY};"
p.add(rel, edge=True, src=rs, tgt=it)
for t in (iv, od, ld):
    p.add(rel, edge=True, src=t, tgt=it)
pages.append(p)

# ---------- 9. States ----------
p = Page("st", "9 State machines", 1500, 600)
p.title("State machine: an inbox item")
s0 = p.dot(40, 245)
rec = p.state("received", 100, 230)
ext = p.state("extracted", 320, 230)
rou = p.state("routed", 580, 120, DATA)
pen = p.state("pending_review", 580, 330, EXT, 170)
app_ = p.state("approved<br>(routed)", 860, 260, DATA)
rej = p.state("rejected", 860, 400, RED)
dis = p.state("discarded<br>(spam)", 580, 230, INFRA)
p.arrow(s0, rec)
p.arrow(rec, ext, "OCR + model")
p.arrow(ext, rou, "checks pass", points=[(395, 145)])
p.arrow(ext, dis, "spam")
p.arrow(ext, pen, "check fails / refusal", points=[(395, 355)])
p.arrow(pen, app_, "Approve (Slack or page)")
p.arrow(pen, rej, "Reject", points=[(665, 425)])
p.text("A second click or an n8n retry changes nothing: states only move forward once.", 100, 500, 900, 22, 11)
p.legend(1150, 300)
pages.append(p)

OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text('<mxfile host="generate_diagrams.py">' + "".join(pg.xml() for pg in pages) + "</mxfile>\n", encoding="utf-8")
print(f"wrote {OUT} ({len(pages)} pages)")
