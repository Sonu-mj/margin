# Decisions
1. **Synthetic-first data.** Real datasets lack revenue/contracts; seeded
   synthetic data makes the economics question answerable and reproducible.
   Labelled everywhere; never presented as real.
2. **No LLM in the money path.** Retrieval quotes clauses; arithmetic is
   deterministic Python. An LLM may later phrase answers, never compute.
3. **TF-IDF + BM25 instead of neural embeddings for MVP.** Zero cost,
   inspectable scores, honest limitation documented. Experiment compares
   keyword/semantic/hybrid on labelled questions.
4. **Stdlib-only server.** Professional constraint: fast, dependable,
   explainable. Framework adoption is a scale decision, not a default.
5. **Ranges over point forecasts.** Simulator reports p10/median/p90 and
   probability of negative margin.
6. **Baseline before model.** Risk prediction must beat rolling average to
   justify complexity; on current synthetic data it does not (see
   experiments.md), and that negative result is reported.
