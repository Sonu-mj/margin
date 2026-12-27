# Known limitations
- All customers, contracts, revenue and usage are **synthetic** (seeded).
  Numbers demonstrate the method, not any real company.
- TF-IDF "semantic" retrieval is word-overlap, weaker than neural
  embeddings on synonyms; corpus is only 10 documents.
- No LLM generation: answers are extractive quotes with citations.
- No auth, multi-tenancy, persistence, or real billing ingestion.
- Rate card is illustrative; real provider prices change and vary by region,
  cache rules and negotiated discounts.
- Risk model test set is 40 synthetic customers; metrics are indicative.
- Routing quality/cost table is synthetic; LLMRouterBench integration is
  future work. Copilot traces can replace usage shape, but contain no
  revenue, contracts, prices or quality labels.
- Simulator assumes lognormal usage variation and simple heavy-user/cache
  effects; it is a scenario tool, not a forecast.
