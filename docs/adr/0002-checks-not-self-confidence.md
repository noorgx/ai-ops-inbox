# 2. Route on checks a person would make, not on the model's confidence

Date: 2026-12-14. Status: accepted.

## Context
A model's self-reported confidence is poorly calibrated. A wrong invoice total booked without review costs money.

## Decision
- An item goes straight through only when every check passes: line arithmetic, line items = subtotal,
  subtotal + tax = total, due date after invoice date, total under 10,000, a reply channel for leads,
  items on orders, valid email formats, and no field the model lists as uncertain.
- Support and "other" always go to a person; spam is discarded.
- The eval measures `unsafe_auto`: items routed without a person while something was wrong.

## Consequences
- Checks catch inconsistent data, not consistent misreads: during development an old build read the subtotal as the
  total with zero tax, which is self-consistent and passed. Only the ground-truth eval catches that class,
  which is why the eval runs in CI and before any model or prompt change.
