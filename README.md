# AI Ops Inbox: email, forms and documents to routed work items

Showcase project (not client work). An operations inbox that reads email, web forms and documents, extracts invoices, orders and leads with structured outputs, and routes them.

- **Intake:** email (SMTP/Gmail), web forms, PDFs and scans, through n8n into the API.
- **Extraction:** one Pydantic schema as structured output for Claude, OpenAI or a rules baseline.
- **Checks:** items are booked without a person only when they pass clerk-style checks.
- **Review queue:** items that fail a check wait for Slack Approve / Reject buttons.

![Review queue: 25 items held, each with the check that failed](docs/screenshots/01-review-queue.png)

## Results

Labeled synthetic set: 50 items (19 invoices: 13 PDFs + 6 scans, 10 orders, 10 leads, 6 support, 5 spam).
Some are wrong on purpose: 3 invoices with bad totals, 2 over 10,000, 2 leads with no contact.

| Measured | Rules baseline (no key, $0) | Claude Opus 5.5 |
|---|---|---|
| Category accuracy | 0.96 (2 spam missed) | needs a key: `run_eval.py --provider claude` |
| Key-field accuracy | 0.885 | |
| Routing decision vs ground truth | 0.76 | |
| Scanned invoices read correctly (OCR) | 6 / 6 | |
| Unsafe auto-routes | 8 (leads without company) | |
| Cost per item | $0 | from real token usage at $4 / $20 per MTok |

The LLM column is empty on purpose: the calls are billed, so they run only with a key and an approved budget.

## What testing found

1. **Intake matches the offline numbers.** Through the real intake (SMTP -> Mailpit -> n8n -> API, and form -> n8n webhook -> API) the pipeline reproduces the offline numbers exactly: **38 / 50 decisions match ground truth**. Every miss goes to a person, none is booked wrongly except the 8 leads missing a company field.
2. **OCR is fast enough.** About 0.3 s per scanned page (Tesseract 5), every key field read on the 6 noisy, rotated scans.
3. **Checks miss consistent misreads.** An old build read the subtotal as the total with zero tax and passed every check. The ground-truth eval catches that class, so it runs in CI ([ADR 2](docs/adr/0002-checks-not-self-confidence.md)).
4. **Tests:** 25 (checks, Claude and OpenAI request shapes against fake clients, Slack signatures, Airtable mirror, live API: idempotent intake, review once, signed Slack buttons).

## How it works

How routing works ([ADR 2](docs/adr/0002-checks-not-self-confidence.md)):

- One Pydantic schema is the structured-output format for every provider.
- An item is booked without a person only when the data passes checks a clerk would make: line arithmetic, subtotal + tax = total, due date after invoice date, under 10,000, a reply channel for leads, items on orders, and no field the model marked as uncertain.
- Support and "other" always go to a person; spam is discarded.

Providers:

| Provider | Call | Notes |
|---|---|---|
| Claude (default) | `beta.messages.parse(output_format=Extraction)` on `claude-opus-5-5` | effort `low`, server-side fallback on refusal, refusal -> review |
| OpenAI | `responses.parse(text_format=Extraction)` | model set explicitly with `OPENAI_MODEL` |
| Rules | regex | baseline and CI default; no key, no cost |

Stack: n8n 3.6.4, FastAPI 0.168, Pydantic 2.14, anthropic SDK 2.20 (Claude Opus 5.5 structured outputs), openai SDK 3.69, Tesseract 5 + pypdf + pdf2image, Postgres 17, Mailpit 1.35, Slack SDK 3.51, pyairtable 3.5, Tabler UI, Docker Compose, GitHub Actions, uv, ruff.

## Screenshots

Local stack after `scripts/e2e.py`: 50 samples through SMTP and the form webhook, rules provider (no API key).

<!-- gallery:screenshots:start -->
5 screenshots from local runs (showcase, not client data).

<table>
<tr><td width="50%" valign="top"><a href="docs/screenshots/01-review-queue.png"><img src="docs/screenshots/01-review-queue.png" alt="Review queue: 25 items held, each with the check that failed"></a><br><sub>Review queue: 25 items held, each with the check that failed</sub></td><td width="50%" valign="top"><a href="docs/screenshots/02-mailpit-intake.png"><img src="docs/screenshots/02-mailpit-intake.png" alt="Intake mailbox (Mailpit) with the sample emails"></a><br><sub>Intake mailbox (Mailpit) with the sample emails</sub></td></tr>
<tr><td width="50%" valign="top"><a href="docs/screenshots/03-n8n-mailbox-intake.png"><img src="docs/screenshots/03-n8n-mailbox-intake.png" alt="n8n mailbox intake: poll every minute, one item per message, send to the API"></a><br><sub>n8n mailbox intake: poll every minute, one item per message, send to the API</sub></td><td width="50%" valign="top"><a href="docs/screenshots/04-n8n-executions.png"><img src="docs/screenshots/04-n8n-executions.png" alt="n8n executions: 46 production runs, 0 failed"></a><br><sub>n8n executions: 46 production runs, 0 failed</sub></td></tr>
<tr><td width="50%" valign="top"><a href="docs/screenshots/05-api-docs.png"><img src="docs/screenshots/05-api-docs.png" alt="API (OpenAPI 3.1)"></a><br><sub>API (OpenAPI 3.1)</sub></td></tr>
</table>
<!-- gallery:screenshots:end -->

## Architecture

<!-- gallery:architecture:start -->
Nine draw.io diagrams; source in `docs/diagrams/architecture.drawio`. Click for full size.

<table>
<tr><td width="33%" valign="top"><a href="docs/diagrams/1-context.png"><img src="docs/diagrams/1-context.png" alt="1. System context"></a><br><sub>1. System context</sub></td><td width="33%" valign="top"><a href="docs/diagrams/2-containers.png"><img src="docs/diagrams/2-containers.png" alt="2. Containers"></a><br><sub>2. Containers</sub></td><td width="33%" valign="top"><a href="docs/diagrams/3-deployment.png"><img src="docs/diagrams/3-deployment.png" alt="3. Deployment"></a><br><sub>3. Deployment</sub></td></tr>
<tr><td width="33%" valign="top"><a href="docs/diagrams/4-data-flow.png"><img src="docs/diagrams/4-data-flow.png" alt="4. Data flow"></a><br><sub>4. Data flow</sub></td><td width="33%" valign="top"><a href="docs/diagrams/5-sequence.png"><img src="docs/diagrams/5-sequence.png" alt="5. Sequence"></a><br><sub>5. Sequence</sub></td><td width="33%" valign="top"><a href="docs/diagrams/6-use-cases.png"><img src="docs/diagrams/6-use-cases.png" alt="6. Use cases"></a><br><sub>6. Use cases</sub></td></tr>
<tr><td width="33%" valign="top"><a href="docs/diagrams/7-modules.png"><img src="docs/diagrams/7-modules.png" alt="7. Modules"></a><br><sub>7. Modules</sub></td><td width="33%" valign="top"><a href="docs/diagrams/8-data-model.png"><img src="docs/diagrams/8-data-model.png" alt="8. ERD"></a><br><sub>8. ERD</sub></td><td width="33%" valign="top"><a href="docs/diagrams/9-state-machines.png"><img src="docs/diagrams/9-state-machines.png" alt="9. State machines"></a><br><sub>9. State machines</sub></td></tr>
</table>
<!-- gallery:architecture:end -->

## Run it

```bash
docker compose up -d --build --wait          # Mailpit :8025, n8n :5678, API :8000
scripts/n8n-setup.sh                         # import + publish the two workflows
uv run python scripts/e2e.py                 # 40 emails + 10 forms through the real intake, scored
open http://localhost:8000/review            # review queue
docker compose run --rm api python eval/run_eval.py --provider rules
ANTHROPIC_API_KEY=... docker compose run --rm -e ANTHROPIC_API_KEY api python eval/run_eval.py --provider claude   # billed
```

Real channels: Gmail through n8n's Gmail trigger (OAuth), `SLACK_BOT_TOKEN` + `SLACK_SIGNING_SECRET`, `AIRTABLE_TOKEN` + `AIRTABLE_BASE_ID`. All optional; without them everything runs locally.

## Cloud version

One 2 vCPU / 4 GB VM runs the stack (about $20/month). Local and CI cost $0 (rules provider). Claude cost per item is measured by `run_eval.py` from real token usage before any production use.

## Decisions

<!-- gallery:decisions:start -->
- [1. n8n runs the connectors; the FastAPI service makes every decision](docs/adr/0001-n8n-for-connectors-api-for-decisions.md)
- [2. Route on checks a person would make, not on the model's confidence](docs/adr/0002-checks-not-self-confidence.md)
- [3. Claude by default, OpenAI adapter, rules baseline; paid runs need a yes](docs/adr/0003-providers-and-cost.md)
- [4. OCR: PDF text layer first, Tesseract for scans](docs/adr/0004-ocr.md)
- [5. Review queue with Slack buttons, idempotent at every step](docs/adr/0005-review-and-slack.md)
<!-- gallery:decisions:end -->

## Limits

- Claude column of the eval is not run: it needs a key and an approved budget.
- Checks catch inconsistent data, not consistent misreads.
- Eval set is synthetic (50 items), not client mail.
- Real channels (Gmail, Slack, Airtable) are optional and need accounts.
