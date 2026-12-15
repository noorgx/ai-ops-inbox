# AI Ops Inbox

Showcase project (not client work). An operations inbox that reads email, web forms and documents, extracts invoices,
orders and leads with structured outputs, and routes them. Items that fail a check go to a review queue with Slack
Approve / Reject buttons.

![Containers](docs/diagrams/02-containers.png)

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

- Through the real intake (SMTP -> Mailpit -> n8n -> API, and form -> n8n webhook -> API) the pipeline reproduces the
  offline numbers exactly: **38 / 50 decisions match ground truth**; every miss goes to a person, none is booked wrongly
  except the 8 leads missing a company field.
- OCR: about 0.3 s per scanned page (Tesseract 5), every key field read on the 6 noisy, rotated scans.
- Tests: 25 (checks, Claude and OpenAI request shapes against fake clients, Slack signatures, Airtable mirror,
  live API: idempotent intake, review once, signed Slack buttons).

The LLM column is empty on purpose: the calls are billed, so they run only with a key and an approved budget.

## Review queue

![Review queue](docs/review-queue.png)

## Screenshots
Local stack after `scripts/e2e.py`: 50 samples through SMTP and the form webhook, rules provider (no API key).

| | |
|---|---|
| ![Review](docs/screenshots/01-review-queue.png) **Review queue:** 25 items held, each with the check that failed | ![Mailpit](docs/screenshots/02-mailpit-intake.png) **Intake mailbox** (Mailpit) with the sample emails |
| ![Flow](docs/screenshots/03-n8n-mailbox-intake.png) **n8n mailbox intake:** poll every minute, one item per message, send to the API | ![Executions](docs/screenshots/04-n8n-executions.png) **n8n executions:** 46 production runs, 0 failed |
| ![API](docs/screenshots/05-api-docs.png) **API** (OpenAPI 3.1) | |

## How routing works ([ADR 2](docs/adr/0002-checks-not-self-confidence.md))

- One Pydantic schema is the structured-output format for every provider.
- An item is booked without a person only when the data passes checks a clerk would make: line arithmetic,
  subtotal + tax = total, due date after invoice date, under 10,000, a reply channel for leads, items on orders,
  and no field the model marked as uncertain. Support and "other" always go to a person; spam is discarded.
- Lesson kept in the ADR: checks catch inconsistent data, not consistent misreads (an old build read the subtotal as the
  total with zero tax and passed every check). The ground-truth eval catches that class, so it runs in CI.

![Sequence](docs/diagrams/05-sequence.png)

## Providers

| Provider | Call | Notes |
|---|---|---|
| Claude (default) | `beta.messages.parse(output_format=Extraction)` on `claude-opus-5-5` | effort `low`, server-side fallback on refusal, refusal -> review |
| OpenAI | `responses.parse(text_format=Extraction)` | model set explicitly with `OPENAI_MODEL` |
| Rules | regex | baseline and CI default; no key, no cost |

## Run it

```
docker compose up -d --build --wait          # Mailpit :8025, n8n :5678, API :8000
scripts/n8n-setup.sh                         # import + publish the two workflows
uv run python scripts/e2e.py                 # 40 emails + 10 forms through the real intake, scored
open http://localhost:8000/review            # review queue
docker compose run --rm api python eval/run_eval.py --provider rules
ANTHROPIC_API_KEY=... docker compose run --rm -e ANTHROPIC_API_KEY api python eval/run_eval.py --provider claude   # billed
```

Real channels: Gmail through n8n's Gmail trigger (OAuth), `SLACK_BOT_TOKEN` + `SLACK_SIGNING_SECRET`,
`AIRTABLE_TOKEN` + `AIRTABLE_BASE_ID`. All optional; without them everything runs locally.

## Cost

Local and CI: $0 (rules provider). One 2 vCPU / 4 GB VM runs the stack (about $20/month).
Claude cost per item is measured by `run_eval.py` from real token usage before any production use.

## Design docs

- ADRs: [docs/adr](docs/adr): n8n vs API split, checks over self-confidence, providers and cost, OCR, review and Slack.
- Diagrams: [docs/diagrams/architecture.drawio](docs/diagrams/architecture.drawio), 9 pages: context, containers,
  deployment, data flow, sequence with review and failure paths, use cases, modules, ERD, state machine.

## Stack

n8n 3.6.4, FastAPI 0.168, Pydantic 2.14, anthropic SDK 2.20 (Claude Opus 5.5 structured outputs), openai SDK 3.69,
Tesseract 5 + pypdf + pdf2image, Postgres 17, Mailpit 1.35, Slack SDK 3.51, pyairtable 3.5, Tabler UI, Docker Compose,
GitHub Actions, uv, ruff.
