"""Seeded Monte Carlo scenario simulator. Ranges, never a single promise."""
import random
import statistics


def simulate(base_rows, price_change_pct=0, customer_growth_pct=0, usage_change_pct=0,
             heavy_share_pct=None, cache_hit_pct=None, retry_change_pct=0,
             model_price_change_pct=0, runs=600, seed=7):
    """base_rows: per-customer monthly economics rows (revenue, cost, heavy)."""
    if not base_rows:
        raise ValueError("no base customers")
    rng = random.Random(seed)
    margins, revenues, costs, loss_counts = [], [], [], []
    n_target = max(1, round(len(base_rows) * (1 + customer_growth_pct / 100)))
    for _ in range(runs):
        rev = cost = 0.0
        losses = 0
        for i in range(n_target):
            base = base_rows[i % len(base_rows)]
            heavy = base["heavy"]
            if heavy_share_pct is not None:
                heavy = rng.random() * 100 < heavy_share_pct
            usage_mult = (1 + usage_change_pct / 100) * rng.lognormvariate(0, 0.35)
            if heavy and not base["heavy"]:
                usage_mult *= 3.0
            if base["heavy"] and not heavy:
                usage_mult /= 3.0
            c = base["cost"] * usage_mult * (1 + model_price_change_pct / 100)
            c *= 1 + retry_change_pct / 200  # retries add calls, not full sessions
            if cache_hit_pct is not None:
                # More cache hits cut input cost; approximate input share 55%.
                c *= 1 - 0.55 * max(-0.5, min(0.9, (cache_hit_pct - 65) / 100)) * 0.9
            r = base["revenue"] * (1 + price_change_pct / 100)
            rev += r
            cost += c
            losses += int(c > r)
        revenues.append(rev)
        costs.append(cost)
        margins.append(100 * (rev - cost) / rev if rev else 0)
        loss_counts.append(losses)

    def pct(xs, q):
        xs = sorted(xs)
        return round(xs[min(len(xs) - 1, int(q * len(xs)))], 2)

    base_rev = sum(r["revenue"] for r in base_rows) * n_target / len(base_rows)
    base_cost = sum(r["cost"] for r in base_rows) * n_target / len(base_rows)
    # Break-even flat price multiplier at median simulated cost.
    median_cost = statistics.median(costs)
    breakeven_price_change = (100 * (median_cost / base_rev - 1)
                              if base_rev else None)
    return {"runs": runs, "seed": seed, "customers_simulated": n_target,
            "revenue": {"p10": pct(revenues, .1), "median": pct(revenues, .5), "p90": pct(revenues, .9)},
            "cost": {"p10": pct(costs, .1), "median": pct(costs, .5), "p90": pct(costs, .9)},
            "margin_pct": {"p10": pct(margins, .1), "median": pct(margins, .5), "p90": pct(margins, .9)},
            "loss_making_customers_median": int(statistics.median(loss_counts)),
            "prob_margin_negative_pct": round(100 * sum(m < 0 for m in margins) / runs, 1),
            "breakeven_price_change_pct": round(breakeven_price_change, 1)
            if breakeven_price_change is not None else None,
            "note": "Hypothetical scenario on synthetic data, not a forecast."}
