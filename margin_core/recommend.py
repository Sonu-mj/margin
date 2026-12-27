"""Evidence-based recommendations. Every claim cites its numbers."""


def recommendations(econ, monthly):
    recs = []
    rows = econ["customers"]
    loss = [r for r in rows if r["loss_making"]]
    if loss:
        worst = loss[0]
        recs.append({
            "problem": f"{len(loss)} of {len(rows)} customers cost more in AI "
                       f"processing than they pay.",
            "evidence": f"Worst: {worst['customer_id']} ({worst['plan']}) revenue "
                        f"${worst['revenue']:.0f}, cost ${worst['cost']:.0f}, "
                        f"margin {worst['margin_pct']:.0f}%, "
                        f"{worst['over_included_x']:.1f}x included cost.",
            "alternatives": "Move heavy flat-plan customers to usage-based billing, "
                            "raise included-cost caps enforcement, or route their "
                            "easy tasks to cheaper models.",
            "uncertainty": "Synthetic demo data; verify with real billing before acting.",
            "next_check": "Check fair-use policy trigger (2x included cost, 2 months)."})
    heavy = [r for r in rows if r["heavy"]]
    if heavy:
        hc = sum(r["cost"] for r in heavy)
        tc = econ["totals"]["cost"] or 1
        recs.append({
            "problem": "A small heavy-user group drives a large share of cost.",
            "evidence": f"{len(heavy)} heavy customers ({100*len(heavy)/len(rows):.0f}% "
                        f"of base) produce {100*hc/tc:.0f}% of processing cost.",
            "alternatives": "Heavy-user tier, per-customer budget alerts, cache and "
                            "retry reduction for their workflows.",
            "uncertainty": "Heavy flag is synthetic in this demo.",
            "next_check": "Inspect their retry rate and reasoning-model share."})
    if len(monthly) >= 2:
        first, last = monthly[0], monthly[-1]
        if last["margin_pct"] is not None and first["margin_pct"] is not None:
            recs.append({
                "problem": "Margin trend over the period.",
                "evidence": f"Margin {first['margin_pct']}% in {first['month']} to "
                            f"{last['margin_pct']}% in {last['month']}; cost "
                            f"${first['cost']:.0f} to ${last['cost']:.0f} per month.",
                "alternatives": "Model routing for easy tasks, cache-hit improvement, "
                                "price or included-cost adjustment before growth spend.",
                "uncertainty": "Trend is from synthetic usage with built-in growth.",
                "next_check": "Run Scenario Lab with +20% usage and current prices."})
    cache = econ["totals"]["cache_savings"]
    recs.append({
        "problem": "Cache is already saving money; is it maxed?",
        "evidence": f"Cache savings total ${cache:.0f} over the period versus "
                    f"uncached pricing.",
        "alternatives": "Raise cache hit rate on repeated system/context tokens; "
                        "measure per workflow before optimising.",
        "uncertainty": "Cache price assumed 10% of input price (synthetic rate card).",
        "next_check": "Compare cache ratio by workflow in Customer Intelligence."})
    if not rows:
        recs.append({"problem": "Insufficient information.", "evidence": "No customers.",
                     "alternatives": "Load usage data.", "uncertainty": "High.",
                     "next_check": "Check ingestion."})
    return recs
