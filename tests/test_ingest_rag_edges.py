import copy
import json
import os
import unittest

from margin_core import data, economics, ingest, rag

DS = data.dataset()
FIXTURE = {  # tiny fixture in the real Copilot trace schema
    "session_id": "s1", "date": "2026-06-06",
    "turns": [{"turn_id": "t1",
               "llm_calls": [
                   {"message_id": "m1", "model": "Model A",
                    "result": "Success",
                    "tokens": {"total": 1100, "prompt": 1000,
                               "completion": 100, "cached": 800}},
                   {"message_id": "m2", "model": "Model A",
                    "result": "Failure",
                    "tokens": {"total": None, "prompt": None,
                               "completion": None, "cached": None}}],
               "tool_batches": [{"function_calls": [
                   {"name": "read", "status": 1},
                   {"name": "edit", "status": 2}]}]}]}


class IngestTest(unittest.TestCase):
    def test_fixture_aggregate_handles_null_tokens(self):
        a = ingest.session_aggregate(ingest.validate_session(FIXTURE))
        self.assertEqual(a["llm_calls"], 2)
        self.assertEqual(a["null_token_calls"], 1)
        self.assertEqual(a["prompt_tokens"], 1000)
        self.assertEqual(a["tool_failures"], 1)

    def test_schema_validation_rejects_bad_rows(self):
        with self.assertRaises(ingest.SchemaError):
            ingest.validate_session({"session_id": "x"})
        bad = copy.deepcopy(FIXTURE)
        bad["turns"][0]["llm_calls"][0]["tokens"]["prompt"] = -5
        with self.assertRaises(ingest.SchemaError):
            ingest.validate_session(bad)

    def test_committed_real_sample_summary(self):
        path = os.path.join(os.path.dirname(__file__), "..", "data",
                            "copilot_sessions_derived.jsonl")
        rows = [json.loads(l) for l in open(path)]
        self.assertEqual(len(rows), 300)
        self.assertTrue(all("real trace" in r["source"] for r in rows))
        s = ingest.summarise([FIXTURE] * 3)
        self.assertIn("synthetic", s["pricing_overlay"])
        self.assertGreater(s["overlay_cache_savings_usd"], 0)


class RagEdgeTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.index = rag.ContractIndex(DS["documents"])

    def test_expired_contract_never_cited(self):
        r = self.index.answer("40 percent discount margin-reason",
                              as_of="2026-12-01", customer_id="CUST-007")
        self.assertNotIn("DOC-006", str(r["citations"]))

    def test_conflicting_discount_detected_and_warned(self):
        docs = copy.deepcopy(DS["documents"])
        clash = copy.deepcopy(docs[5])  # DOC-006 clone, different discount
        clash.update(doc_id="DOC-099", version=9,
                     text="Synthetic Customer 07 receives a 10 percent "
                          "discount on margin-reason processing.")
        docs.append(clash)
        found = rag.detect_contradictions(docs)
        self.assertTrue(any("DOC-099" in c["docs"] for c in found))
        r = rag.ContractIndex(docs).answer(
            "discount margin-reason customer 07", as_of="2026-06-01",
            customer_id="CUST-007")
        self.assertIn("WARNING", r["answer"])
        self.assertTrue(r["contradictions"])

    def test_conflicting_rate_card_price_detected(self):
        docs = [
            {"doc_id": "A", "title": "Card A", "customer_id": None,
             "plan": None, "model": "m", "version": 1,
             "effective_from": "2026-01-01", "effective_to": None,
             "text": "m output price 10.00 USD per million tokens."},
            {"doc_id": "B", "title": "Card B", "customer_id": None,
             "plan": None, "model": "m", "version": 2,
             "effective_from": "2026-06-01", "effective_to": None,
             "text": "m output price rises to 12.00 USD per million tokens."}]
        self.assertEqual(len(rag.detect_contradictions(docs)), 1)
        docs[0]["effective_to"] = "2026-05-31"  # versioning, not conflict
        self.assertEqual(rag.detect_contradictions(docs), [])

    def test_neural_path_falls_back_honestly(self):
        os.environ["MARGIN_EMBEDDINGS"] = "neural"
        try:
            idx = rag.ContractIndex(DS["documents"])
            # Either a real local model or a labelled TF-IDF fallback;
            # never a silent claim of neural retrieval.
            self.assertTrue("neural" in idx.embedding_mode
                            or "fallback" in idx.embedding_mode)
            self.assertTrue(idx.search("discount", as_of="2026-06-01"))
        finally:
            del os.environ["MARGIN_EMBEDDINGS"]

    def test_custom_embedder_used_for_semantic(self):
        idx = rag.ContractIndex(DS["documents"],
                                embedder=lambda texts: [[1.0, 0.0]] * len(texts))
        self.assertEqual(idx.embedding_mode, "custom callable")
        self.assertTrue(idx.search("discount", as_of="2026-06-01"))


class EconomicsEdgeTest(unittest.TestCase):
    def test_zero_revenue_margin_is_none_not_crash(self):
        plans = {"Free": {"price_usd": 0, "included_cost_usd": 0}}
        cust = [{"customer_id": "C1", "name": "Free User", "plan": "Free",
                 "seats": 1, "heavy": False}]
        usage = [{"event_id": "E1", "customer_id": "C1", "month": "2026-07",
                  "workflow": "w", "model": "margin-mini", "sessions": 10,
                  "llm_calls": 50, "retries": 0, "input_tokens": 1_000_000,
                  "cached_input_tokens": 0, "output_tokens": 100_000,
                  "successful_sessions": 9}]
        r = economics.customer_economics(cust, usage, plans, DS["rate_card"])
        self.assertIsNone(r["customers"][0]["margin_pct"])
        self.assertTrue(r["customers"][0]["loss_making"])
        self.assertIsNone(r["totals"]["margin_pct"])

    def test_duplicate_events_counted_once(self):
        e = {"event_id": "E1", "customer_id": "CUST-001", "month": "2026-07",
             "workflow": "w", "model": "margin-mini", "sessions": 1,
             "llm_calls": 1, "retries": 0, "input_tokens": 1000,
             "cached_input_tokens": 0, "output_tokens": 100,
             "successful_sessions": 1}
        out, dupes = economics.dedupe([e, dict(e), dict(e)])
        self.assertEqual((len(out), dupes), (1, 2))


if __name__ == "__main__":
    unittest.main()
