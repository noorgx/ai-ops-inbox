# 1. n8n runs the connectors; the FastAPI service makes every decision

Date: 2026-12-14. Status: accepted.

## Context
n8n is quick for wiring mailboxes, webhooks and SaaS apps, but logic inside workflow nodes is hard to test and review.

## Decision
- n8n 3.6 (self-hosted, Postgres): "Mailbox intake" polls unread mail every minute and posts each message id to the API;
  "Contact form" is a webhook that forwards form fields. Retries on both HTTP nodes (3 tries, 5 s apart).
- The API owns OCR, extraction, checks, routing, the review queue and Slack approvals, all covered by pytest.
- Workflows are files (`n8n/workflows.json`) imported and published by `scripts/n8n-setup.sh`, so they are versioned
  and reproducible, not edited only in the UI.

## Consequences
- Swapping Mailpit for Gmail or adding a channel is an n8n change; behavior changes are code changes with tests.
