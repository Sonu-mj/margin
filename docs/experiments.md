# Experiments (actual run results, synthetic data, 27 Dec 2026)
Reproduce: `python3 -m unittest discover -s tests` and open Experiments tab.

## E1. Retrieval: keyword vs semantic vs hybrid
8 labelled contract questions, date/customer filtered, expected doc in top-3.
| Method | Hit rate @3 | MRR |
|---|---|---|
| BM25 keyword | 1.000 | 0.938 |
| TF-IDF semantic | 1.000 | 0.938 |
| Hybrid | 1.000 | 0.938 |
Honest read: corpus is tiny (10 docs), so methods tie. Hybrid is kept for
exact-term safety (model names, percentages), not because it won here.
Bigger corpus needed to differentiate.

## E2. Cost-risk prediction
Predict Dec 2026 cost overrun (cost > revenue), train Jul-Nov only.
| Model | Precision | Recall | MAE cost |
|---|---|---|---|
| Rolling-average baseline | 1.000 | 0.800 | $46.00 |
| Logistic regression (from scratch) | 1.000 | 0.800 | $46.00 |
Negative result: logistic regression does **not** beat the baseline on this
synthetic set (40 test customers, 5 actual overruns). Baseline is the
recommended method until real data says otherwise.

## E3. Model routing (synthetic benchmark, 3,000 tasks)
| Strategy | Total cost | Avg quality | Cost/success |
|---|---|---|---|
| Always cheapest | $12.00 | 0.784 | $0.0051 |
| Fixed mid | $54.00 | 0.892 | $0.0202 |
| Difficulty router | $78.44 | 0.900 | $0.0291 |
| Always best | $420.00 | 0.946 | $0.1480 |
Router keeps 95% of best quality at 19% of its cost in this synthetic
table. Replace table with LLMRouterBench results for real numbers.

## E4. Margin story in synthetic data
Monthly contribution margin falls 68.5% (Jul) to 32.0% (Dec) as usage and
reasoning-model share grow against flat subscription prices; 4 of 40
customers are loss-making over 6 months. This pattern is built into the
synthetic generator to test detection, not observed from a real company.

## E5. Real trace slice (GitHub Copilot Coding Agent Traces 2026, CC-BY)
First 300 sessions of 2026-06-06 shard-0000, streamed (full release ~3 GB
not downloaded). Convenience slice, not a random sample.
| Measure | Value |
|---|---|
| Sessions / LLM calls / tool calls | 300 / 8,281 / 7,360 |
| Tool failure rate | 9.05% |
| Calls with null token counts | 280 (counted, excluded, never invented) |
| Cached share of prompt tokens | 88.5% |
| Tokens per session: median / p90 / max | 219k / 4.41M / 33.5M |
| Synthetic-priced overlay cost | $131.13 total, $0.44/session; cache saves $402 vs no-cache |
Usage is real; pricing is a synthetic overlay (anonymized models have no
real price) and is labelled as such in code, API and UI data. The heavy
tail (max session = 152x median) is exactly the margin risk MARGIN models.
Reproduce: `python3 scripts/fetch_copilot_sample.py`

## E6. Retrieval, expanded eval set (16 labelled questions)
| Method | Hit rate @3 | MRR |
|---|---|---|
| BM25 keyword | 1.000 | 0.927 |
| TF-IDF semantic | 1.000 | 0.969 |
| Hybrid | 1.000 | 0.969 |
Still a 10-document corpus: hit rate ties, MRR slightly favours
semantic/hybrid. Neural embeddings are now config-gated
(`MARGIN_EMBEDDINGS=neural`, local sentence-transformers, TF-IDF fallback
labelled in API output); not benchmarked here because the model is not
installed in the zero-dependency deploy. No claim made for it.
