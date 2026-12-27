"""Deterministic customer economics. No LLM ever touches money here."""


class PricingError(ValueError):
    pass


def event_cost(event, rate_card, discount_pct=0.0):
    model = event["model"]
    if model not in rate_card:
        raise PricingError(f"missing price for model {model!r}")
    for k in ("input_tokens", "cached_input_tokens", "output_tokens"):
        if event[k] < 0:
            raise PricingError(f"negative {k}")
    if event["cached_input_tokens"] > event["input_tokens"]:
        raise PricingError("cached tokens exceed input tokens")
    r = rate_card[model]
    fresh = event["input_tokens"] - event["cached_input_tokens"]
    cost = (fresh * r["input"] + event["cached_input_tokens"] * r["cached_input"]
            + event["output_tokens"] * r["output"]) / 1_000_000
    no_cache = (event["input_tokens"] * r["input"]
                + event["output_tokens"] * r["output"]) / 1_000_000
    return cost * (1 - discount_pct / 100), (no_cache - cost)


def dedupe(events):
    seen, out, dupes = set(), [], 0
    for e in events:
        if e["event_id"] in seen:
            dupes += 1
            continue
        seen.add(e["event_id"])
        out.append(e)
    return out, dupes


def customer_economics(customers, usage, plans, rate_card, month=None):
    usage, dupes = dedupe(usage)
    by_cust = {}
    for c in customers:
        by_cust[c["customer_id"]] = {
            "customer_id": c["customer_id"], "name": c["name"], "plan": c["plan"],
            "seats": c["seats"], "heavy": c["heavy"], "revenue": 0.0, "cost": 0.0,
            "cache_savings": 0.0, "sessions": 0, "successful_sessions": 0,
            "llm_calls": 0, "retries": 0, "input_tokens": 0, "output_tokens": 0,
            "cached_input_tokens": 0, "months": set(), "by_model": {}, "by_workflow": {}}
    months_present = sorted({e["month"] for e in usage
                             if month is None or e["month"] == month})
    for e in usage:
        if month and e["month"] != month:
            continue
        row = by_cust.get(e["customer_id"])
        if row is None:
            continue
        cost, saved = event_cost(e, rate_card)
        row["cost"] += cost
        row["cache_savings"] += saved
        row["months"].add(e["month"])
        for k in ("sessions", "successful_sessions", "llm_calls", "retries",
                  "input_tokens", "output_tokens", "cached_input_tokens"):
            row[k] += e[k]
        for bucket, key in ((row["by_model"], e["model"]),
                            (row["by_workflow"], e["workflow"])):
            b = bucket.setdefault(key, {"cost": 0.0, "sessions": 0})
            b["cost"] += cost
            b["sessions"] += e["sessions"]
    n_months = max(1, len(months_present))
    rows = []
    for row in by_cust.values():
        row["revenue"] = plans[row["plan"]]["price_usd"] * n_months
        row["contribution"] = row["revenue"] - row["cost"]
        row["margin_pct"] = (100 * row["contribution"] / row["revenue"]
                             if row["revenue"] else None)
        row["cost_per_session"] = row["cost"] / row["sessions"] if row["sessions"] else None
        row["cost_per_success"] = (row["cost"] / row["successful_sessions"]
                                   if row["successful_sessions"] else None)
        row["included_cost"] = plans[row["plan"]]["included_cost_usd"] * n_months
        row["over_included_x"] = row["cost"] / row["included_cost"] if row["included_cost"] else None
        row["loss_making"] = row["contribution"] < 0
        row["months"] = sorted(row["months"])
        for bucket in (row["by_model"], row["by_workflow"]):
            for v in bucket.values():
                v["cost"] = round(v["cost"], 2)
        for k in ("revenue", "cost", "contribution", "cache_savings", "included_cost"):
            row[k] = round(row[k], 2)
        for k in ("margin_pct", "cost_per_session", "cost_per_success", "over_included_x"):
            if row[k] is not None:
                row[k] = round(row[k], 3)
        rows.append(row)
    rows.sort(key=lambda r: r["contribution"])
    total_rev = sum(r["revenue"] for r in rows)
    total_cost = sum(r["cost"] for r in rows)
    plans_summary = {}
    for r in rows:
        p = plans_summary.setdefault(r["plan"], {"plan": r["plan"], "customers": 0,
            "revenue": 0.0, "cost": 0.0, "loss_making": 0})
        p["customers"] += 1
        p["revenue"] += r["revenue"]
        p["cost"] += r["cost"]
        p["loss_making"] += int(r["loss_making"])
    for p in plans_summary.values():
        p["contribution"] = round(p["revenue"] - p["cost"], 2)
        p["margin_pct"] = round(100 * p["contribution"] / p["revenue"], 1) if p["revenue"] else None
        p["revenue"], p["cost"] = round(p["revenue"], 2), round(p["cost"], 2)
    return {"customers": rows, "months": months_present, "duplicates_removed": dupes,
            "totals": {"revenue": round(total_rev, 2), "cost": round(total_cost, 2),
                       "contribution": round(total_rev - total_cost, 2),
                       "margin_pct": round(100 * (total_rev - total_cost) / total_rev, 1)
                       if total_rev else None,
                       "loss_making_customers": sum(r["loss_making"] for r in rows),
                       "customers": len(rows),
                       "cache_savings": round(sum(r["cache_savings"] for r in rows), 2)},
            "plans": sorted(plans_summary.values(), key=lambda p: p["revenue"])}


def monthly_series(customers, usage, plans, rate_card):
    months = sorted({e["month"] for e in usage})
    out = []
    for m in months:
        r = customer_economics(customers, usage, plans, rate_card, month=m)
        out.append({"month": m, **r["totals"]})
    return out
