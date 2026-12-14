# 3. Claude by default, OpenAI adapter, rules baseline; paid runs need a yes

Date: 2026-12-14. Status: accepted.

## Decision
- One Pydantic schema (`Extraction`) is the structured-output format for every provider.
- Claude: `beta.messages.parse` on `claude-opus-5-5`, `output_format=Extraction`, effort `low` (thinking cannot be
  disabled on Opus 5.5; effort is the cost control), server-side fallback on refusal; a refusal goes to review.
- OpenAI: `responses.parse` with the same schema; the model is set explicitly (`OPENAI_MODEL`), no guessed default.
- Rules: regex baseline with no key and no cost; it is what the LLM must beat and what CI runs.
- Live LLM runs are billed: they run only with a key and after the user approves a budget.

## Consequences
- `eval/run_eval.py --provider claude` reports accuracy, unsafe auto-routes and cost per item from real token usage.
