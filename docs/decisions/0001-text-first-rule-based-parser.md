# 0001: Text-first slice with a rule-based parser

Date: 2026-12-20 · Status: accepted

## Decision

The first working slice turns typed text into a draft using simple rules
(split lines, read numbers and units, match product names with fuzzy matching)
instead of a machine-learning model.

## Why

- It runs instantly on a CPU laptop with no model download.
- Every result can be explained and unit-tested.
- Kiryana orders are short and follow a few patterns ("2 ture cheeni", "cheeni 2 kg").
- The blueprint says: use rules for known formats; add models only where they measurably help.

## Consequences

- Unusual sentences ("pichli dafa jitna tha utna hi") will not parse. The user can add lines by hand.
- Voice and OCR will feed their text into the same parser, so improving it helps every input type.
- If a model is added later, it goes behind `parse_order_text()` and must beat the rules on an evaluation set.
