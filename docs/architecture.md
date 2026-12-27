# Architecture

## Three alternatives considered
| Option | Shape | Pros | Cons | Verdict |
|---|---|---|---|---|
| A. Notebook + dashboard | Pandas analysis, static charts | Fastest to build | No RAG, no live simulation, not a product | Rejected: fails central question interactively |
| B. Full stack (FastAPI + Postgres + Qdrant + React + LLM API) | Production-style services | Closest to real SaaS | Heavy, paid API, hard to explain/deploy free, many failure points | Rejected for MVP; documented as scale-up path |
| C. Modular Python monolith, stdlib only (chosen) | Deterministic core modules + hybrid retrieval + vanilla JS UI, one process | Zero dependencies, fast cold start, every number traceable, free deploy, explainable line by line | TF-IDF not neural embeddings; in-memory data; no auth/multi-tenancy | **Chosen** |

## Chosen architecture
```
Synthetic seeded data (customers, usage, contracts)   [labelled synthetic]
        |
        v
margin_core/data.py ----> economics.py  deterministic money math (tested)
        |                 rag.py        BM25 + TF-IDF hybrid, date/customer
        |                               filters, citations, no LLM needed
        |                 simulator.py  seeded Monte Carlo scenarios
        |                 risk.py       baseline vs logistic regression
        |                 routing.py    cost-quality strategy comparison
        |                 recommend.py  evidence-cited recommendations
        v
app.py  stdlib HTTP server, compute-once cache, gzip, JSON APIs
        v
static/ vanilla JS UI: Overview, Customers, Scenario Lab, Evidence, Experiments
```

## Technology choices
| Choice | Problem it solves | Alternatives | Why here | Limitation | Replace when |
|---|---|---|---|---|---|
| Python stdlib only | Deploy free, zero install failures | FastAPI/Flask | Explainable, instant cold start | Hand-rolled routing | Auth, many endpoints, team grows |
| In-memory seeded data | Reproducible demo numbers | Postgres/DuckDB | No DB setup; tests exact | Not persistent/multi-user | Real customer data arrives |
| BM25 + TF-IDF hybrid | Exact terms (model names, %) + wording overlap | Embeddings + Qdrant | No model download/API cost; scores inspectable | Weaker synonyms than neural embeddings | Corpus grows / semantic misses measured |
| Extractive cited answers | Trust: quote clause, never invent | LLM generation | No hallucinated prices/dates | Less fluent | With groundedness eval + provider key |
| Monte Carlo simulation | Uncertainty ranges for pricing decisions | Single forecast | Seeded, reproducible | Assumptions are simple | Real usage distributions available |
| Vanilla JS + CSS bars | Fast load, no build step | React + chart lib | ~20 KB total frontend | Manual DOM code | UI complexity grows |

## Data flow rules
1. Money is computed only in `economics.py` (deterministic, unit-tested).
2. RAG filters by customer/plan/model/effective-date **before** ranking.
3. Below-threshold retrieval returns "insufficient information".
4. Synthetic data is labelled in UI, API (`"synthetic": true`) and docs.
5. API responses are cached; static assets get long cache headers; gzip on.
