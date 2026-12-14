# 5. Review queue with Slack buttons, idempotent at every step

Date: 2026-12-14. Status: accepted.

## Decision
- Review items post a Slack Block Kit message with Approve / Reject; `/slack/actions` verifies the signing secret
  (forged or stale requests get 401). Without a bot token, messages are logged (local mode).
- The same queue has a page (`/review`, Tabler UI) for people outside Slack.
- Idempotency: `UNIQUE (source, external_id)` on intake (the same email or form twice is one item); a second approve
  changes nothing; destination inserts ignore duplicates.

## Consequences
- n8n retries and double clicks in Slack are safe. Approving writes the record to its destination table.
