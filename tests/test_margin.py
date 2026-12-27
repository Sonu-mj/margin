import unittest

from margin_core import data, economics, rag, simulator, risk, routing

DS = data.dataset()


class EconomicsTest(unittest.TestCase):
    def test_cost_math(self):
        e = {"model": "margin-fast", "input_tokens": 1_000_000,
             "cached_input_tokens": 0, "output_tokens": 1_000_000}
        cost, saved = economics.event_cost(e, DS["rate_card"])
        self.assertAlmostEqual(cost, 0.30 + 2.50)
        self.assertAlmostEqual(saved, 0.0)

    def test_cache_cheaper(self):
        e = {"model": "margin-fast", "input_tokens": 1_000_000,
             "cached_input_tokens": 1_000_000, "output_tokens": 0}
        cost, saved = economics.event_cost(e, DS["rate_card"])
        self.assertAlmostEqual(cost, 0.03)
        self.assertGreater(saved, 0)

    def test_missing_price_and_negative_tokens(self):
        with self.assertRaises(economics.PricingError):
            economics.event_cost({"model": "nope", "input_tokens": 1,
                                  "cached_input_tokens": 0, "output_tokens": 1},
                                 DS["rate_card"])
        with self.assertRaises(economics.PricingError):
            economics.event_cost({"model": "margin-mini", "input_tokens": -1,
                                  "cached_input_tokens": 0, "output_tokens": 0},
                                 DS["rate_card"])

    def test_duplicates_removed_and_totals(self):
        usage = DS["usage"] + [DS["usage"][0]]
        r = economics.customer_economics(DS["customers"], usage,
                                         DS["plans"], DS["rate_card"])
        self.assertEqual(r["duplicates_removed"], 1)
        self.assertEqual(r["totals"]["customers"], 40)
        self.assertAlmostEqual(r["totals"]["revenue"] - r["totals"]["cost"],
                               r["totals"]["contribution"], places=1)


class RagTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.index = rag.ContractIndex(DS["documents"])

    def test_effective_date_filtering(self):
        june = self.index.answer("discount margin-reason customer 07",
                                 as_of="2026-06-01", customer_id="CUST-007")
        nov = self.index.answer("discount margin-reason customer 07",
                                as_of="2026-11-01", customer_id="CUST-007")
        self.assertIn("40 percent", june["answer"])
        self.assertIn("25 percent", nov["answer"])
        self.assertNotIn("DOC-007", str(june["citations"]))

    def test_missing_information(self):
        r = self.index.answer("refund policy annual contracts zebra",
                              as_of="2026-06-01")
        self.assertFalse(r["grounded"])

    def test_other_customer_docs_excluded(self):
        hits = self.index.search("discount margin-reason", as_of="2026-06-01",
                                 customer_id="CUST-001")
        self.assertNotIn("DOC-006", [h["doc_id"] for h in hits])

    def test_retrieval_eval_runs(self):
        r = rag.evaluate_retrieval(self.index)
        self.assertEqual(set(r), {"keyword", "semantic", "hybrid"})
        for v in r.values():
            self.assertGreaterEqual(v["hit_rate_at_3"], 0.5)


class SimulatorRiskRoutingTest(unittest.TestCase):
    def test_simulator_reproducible(self):
        rows = [{"revenue": 199, "cost": 150, "heavy": False}] * 20
        a = simulator.simulate(rows, seed=3)
        b = simulator.simulate(rows, seed=3)
        self.assertEqual(a, b)
        dearer = simulator.simulate(rows, price_change_pct=50, seed=3)
        self.assertGreater(dearer["margin_pct"]["median"], a["margin_pct"]["median"])

    def test_risk_chronological(self):
        monthly = {}
        for e in DS["usage"]:
            cost, _ = economics.event_cost(e, DS["rate_card"])
            monthly.setdefault(e["customer_id"], {}).setdefault(e["month"], 0.0)
            monthly[e["customer_id"]][e["month"]] += cost
        r = risk.evaluate(DS["customers"], monthly, DS["plans"])
        self.assertEqual(r["test_month"], "2026-12")
        self.assertIn("baseline_rolling_average", r)

    def test_routing_router_between_extremes(self):
        s = routing.compare()["strategies"]
        self.assertLess(s["difficulty_router"]["total_cost_usd"],
                        s["always_best"]["total_cost_usd"])
        self.assertGreater(s["difficulty_router"]["avg_quality"],
                           s["always_cheapest"]["avg_quality"])


if __name__ == "__main__":
    unittest.main()
