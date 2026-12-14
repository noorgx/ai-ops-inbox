#!/usr/bin/env bash
# Import the n8n workflows and publish (activate) them. In regular mode n8n picks published workflows up on restart.
set -euo pipefail
cd "$(dirname "$0")/.."
export MSYS_NO_PATHCONV=1
docker compose exec -T n8n n8n import:workflow --input=/workflows/workflows.json
for id in mailboxIntake01 contactForm0001; do docker compose exec -T n8n n8n publish:workflow --id=$id; done
docker compose restart n8n
curl -sf --retry 30 --retry-all-errors --retry-delay 2 -o /dev/null http://localhost:5678/healthz && echo "n8n ready"
