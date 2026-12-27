# MARGIN — Economic Intelligence Engine for AI Startups

**Live demo:** https://margin-78q2.onrender.com · **Tests:** 21 passing · **Dependencies:** none (Python stdlib only)

Free instance may spin down, so the first load can take up to a minute.

![MARGIN overview](docs/assets/preview.png)

## Why

AI startups sell flat subscriptions, but every agent task costs real money:
tokens, retries, tool calls, reasoning models. A few heavy customers can
quietly cost more than they pay. Cost dashboards show total spend; they
rarely answer the question that matters:

> **Can an AI startup grow its customer base without destroying
> contribution margins?**

Research context: average AI product gross margin was reported at 45% in
2025 versus 60–80%+ for traditional SaaS, because inference is cost of
goods sold. Sources and full analysis: [docs/research.md](docs/research.md).

**Who it hurts:** founders pricing plans blind, finance teams who see the
API bill but not which customer caused it, and product teams choosing
models without cost-per-success numbers.

## What

| Workspace | What it does |
|---|---|
| **Overview** | Revenue, AI cost, margin trend, plan profitability, evidence-based recommendations |
| **Customer Intelligence** | Per-customer contribution, cost/session, cost/success, model and workflow mix |
| **Scenario Lab** | Seeded Monte Carlo: price, growth, usage, heavy users, cache, retries, model prices |
| **Evidence Explorer** | Contract-aware RAG: ask about discounts, expiry, included cost; answers quote clauses with citations |
| **Experiments** | Retrieval comparison, cost-risk prediction, model-routing cost vs quality |

Every number is computed live from the data by tested Python code. Nothing
in the UI is hardcoded. **Demo customers, contracts and revenue are
synthetic** (seeded and labelled). One real usage slice is included:
300 GitHub Copilot agent sessions (CC-BY, `data/ATTRIBUTION.md`) with a
clearly separated synthetic pricing overlay, because the traces contain
no revenue, contracts or prices; see research doc.

## How

![Architecture](docs/assets/architecture.svg)

- **Deterministic economics engine** (`margin_core/economics.py`) — token,
  cache, retry and success accounting per customer/plan/workflow. No LLM
  ever computes money.
- **Real-data ingestion** (`margin_core/ingest.py`,
  `scripts/fetch_copilot_sample.py`) — streamed, schema-validated Copilot
  trace slice; null token counts counted, never invented.
- **Contract-aware RAG** (`margin_core/rag.py`) — BM25 + TF-IDF hybrid
  (optional local neural embeddings behind `MARGIN_EMBEDDINGS=neural`,
  labelled TF-IDF fallback), contradiction detection with warnings,
  retrieval implemented from scratch, filtered by customer and
  **effective date before ranking**, so an expired discount can never be
  cited for a later month. Extractive answers with citations;
  "insufficient information" below threshold. No paid API required.
- **Scenario simulator** (`simulator.py`) — 600-run seeded Monte Carlo,
  p10/median/p90 margin, loss-making count, break-even price change.
- **Risk + routing** (`risk.py`, `routing.py`) — rolling-average baseline
  vs logistic regression from scratch (chronological split, no leakage);
  routing strategies compared on cost per successful task.
- **Server** (`app.py`) — Python standard library only, compute-once
  caching, gzip, ~20 KB vanilla-JS frontend. Fast cold start, free deploy.

Tech choices, alternatives and trade-offs: [docs/architecture.md](docs/architecture.md).

## Results (actual runs, synthetic data)

| Experiment | Result |
|---|---|
| Retrieval hit rate @3 (16 labelled questions) | Keyword/Semantic/Hybrid all 1.000; MRR 0.927 / 0.969 / 0.969 (tiny corpus, tie reported honestly) |
| Real Copilot traces (300 sessions, CC-BY) | 88.5% of prompt tokens cached; median 219k tokens/session, max 33.5M; synthetic-priced overlay $0.44/session |
| Cost-risk prediction (Dec 2026 overruns) | Baseline precision 1.00 / recall 0.80; logistic regression **did not beat baseline** |
| Model routing (3,000 synthetic tasks) | Difficulty router: 95% of best quality at 19% of always-best cost |
| Margin story in demo data | Monthly margin 68.5% → 32.0% as usage grows against flat prices; 4/40 customers loss-making |

Details and negative results: [docs/experiments.md](docs/experiments.md) ·
Limitations: [docs/known_limitations.md](docs/known_limitations.md)

## Run it

```bash
git clone https://github.com/Sonu-mj/margin.git
cd margin
python3 app.py            # http://localhost:8000
make test                               # 21 tests, CI-ready
```

No installs, no API keys, no database. Python 3.10+.

## Docs

- [Research](docs/research.md) — verified findings, datasets, product gap
- [Architecture](docs/architecture.md) — alternatives, choices, trade-offs
- [Decisions](docs/decisions.md) · [Data dictionary](docs/data_dictionary.md)
- [Experiments](docs/experiments.md) · [Known limitations](docs/known_limitations.md)
- [AI-assisted development](docs/ai_assisted_development.md) — transparent record

Built by **Jadhav Srinivas Maruti** · MIT License
