# Data dictionary (all demo data synthetic, seed 42)
| Entity | Key fields | Notes |
|---|---|---|
| Customer | customer_id, name, plan, seats, heavy | 40 synthetic customers |
| Plan | price_usd, included_cost_usd | Starter 49/30, Growth 199/120, Scale 799/480 |
| Usage event | event_id, customer_id, month, workflow, model, sessions, llm_calls, retries, input/cached/output tokens, successful_sessions | Monthly aggregates, Jul-Dec 2026, 2,880 events |
| Rate card | model -> input/output/cached USD per 1M tokens | Illustrative synthetic prices, generic model names |
| Contract document | doc_id, title, customer_id, plan, model, version, effective_from/to, text | 10 synthetic policies/amendments/discounts |
| Contribution | revenue - AI processing cost | Deterministic, economics.py |
| Margin % | 100 * contribution / revenue | Per customer, plan, month |
| Cost per success | cost / successful_sessions | Only where outcome labels exist |
