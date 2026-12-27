# Research

Verified 27 Dec 2026. Sources are linked; secondary summaries are labelled.
Nothing here claims this problem is unsolved.

## 1. AI products have structurally lower margins than SaaS
- **Problem:** every customer task triggers paid model inference, so cost
  scales with usage while subscription revenue is often flat per seat.
- **Who:** AI-native startups, especially agentic products.
- **Evidence:** ICONIQ State of AI 2026 (via secondary summary) puts average
  AI product gross margin at 45% in 2025, projected 53% in 2026, versus
  60-80%+ for traditional software (a16z). Bessemer "Supernovas" reportedly
  grew fast at ~25% gross margin.
  Sources: https://www.1752.vc/learn/ai-gross-margins-and-inference-costs ,
  https://www.ertas.ai/blog/ai-startup-gross-margins-inference
- **Existing approaches:** cost dashboards, per-token price cuts.
- **MARGIN difference:** joins cost to *customer revenue and contract terms*,
  so margin is per customer, not just total spend.
- **Measure:** contribution margin per customer/plan, loss-making share.

## 2. Agents make consumption unpredictable
- **Problem:** agent loops, retries, tool calls and reasoning tokens multiply
  calls per task; prompt tokens per request reportedly grew ~4x since early
  2024 (OpenRouter/a16z study via secondary summary, source above).
- **Evidence from real traces:** GitHub Copilot Coding Agent Dataset 2026:
  301,026 sessions, 9.31M LLM calls, avg 7.83 LLM calls and 7.3 tool calls
  per user turn, 631.4B prompt tokens of which 540.95B cached.
  Source: https://github.com/Azure/AzurePublicDataset/blob/master/GitHubCopilotCodingAgentDataset2026.md
- **MARGIN difference:** cost per session and per successful outcome, retry
  and cache accounting, heavy-user detection.
- **Measure:** cost/session, cost/success, cache savings, retry share.

## 3. Pricing: subscription vs usage
- **Problem:** flat/unlimited plans transfer usage risk to the startup;
  pure usage pricing transfers bill shock to the customer. Coding tools have
  visibly moved toward subscription + metered credits/allowances in 2026
  (secondary pricing trackers, checked Dec 2026):
  https://www.scaler.com/topics/claude-code-pricing/
- **MARGIN difference:** Scenario Lab tests price, included-cost and
  heavy-user share changes before a pricing change is shipped.
- **Measure:** simulated margin distribution, break-even price change.

## 4. Model routing trades cost against quality
- **Evidence:** RouteLLM (LMSYS, 2024) reports >85% cost reduction on
  MT-Bench, 45% MMLU, 35% GSM8K versus GPT-4 only, at 95% of GPT-4
  performance, routing between strong/weak models.
  Source: https://www.lmsys.org/blog/2024-07-01-routellm ,
  paper https://arxiv.org/html/2406.18665v1
- **MARGIN difference:** routing is evaluated as cost per successful task
  inside customer economics, not as a standalone benchmark score.
- **Measure:** avg quality, total cost, cost per success by strategy.

## 5. Existing products and the gap
Observability/gateway tools (Langfuse, Helicone, Portkey, LiteLLM) track
cost per user/request well, but comparisons checked in Nov-Dec 2026 report
they do not import subscription revenue to compute margin; newer niche
tools (FiscaLLM, MarginDash, Spendline, Ganivra) add revenue/margin views.
Sources (vendor/comparison pages, treat pricing as changeable):
https://fiscallm.com/compare , https://ganivra.com/blog/helicone-alternatives ,
https://costbrake.com/guides/llm-cost-tracking-tools
- **Gap MARGIN targets:** contract-aware pricing (discounts, expiry,
  amendments, effective dates) + deterministic margin + scenario simulation
  + evidence citations in one explainable system. This is a portfolio
  prototype, not a claim of beating production products.

## 6. Datasets checked
### GitHub Copilot Coding Agent Dataset 2026
301,026 sessions, 1-7 Jun 2026, ~3.07 GB in 7 daily tar.gz archives,
JSONL shards of ~500 sessions, CC-BY (version not stated). Fields: session/
turn/LLM-call/tool-batch metadata, tokens incl. cached, duration, anonymized
model, success status. **No** text, cost, price or quality score; models
anonymized, so real per-model pricing cannot be attached. Laptop-usable by
streaming one shard/day. Schema:
https://github.com/Azure/AzurePublicDataset/blob/master/analysis/GitHubCopilotCodingAgents/schema.json
### LLMRouterBench
33 models, 21+ datasets, 400K+ instances, per-instance prompt/prediction/
score/cost/token fields, flagship price table. MIT badge vs GitHub "Other"
licence conflict: verify before commercial use. Disk size not stated;
subset by dataset/model. Re-collection (~1K GPU hours + $3000 API, stated)
is not laptop work; pre-collected results are.
Source: https://github.com/ynulihao/LLMRouterBench
### Decision for MVP
Neither dataset contains customer revenue or contracts, which MARGIN's
central question needs. MVP therefore uses clearly-labelled synthetic
customers/contracts/usage (seeded, reproducible), with ingestion points
designed so Copilot traces (usage shape) and LLMRouterBench (routing
quality/cost) can replace synthetic parts later.
