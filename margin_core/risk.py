"""Cost-risk prediction: will next month's AI cost exceed subscription revenue?

Two honest approaches compared on a chronological split (train on earlier
months, test on the last month, so no future leakage):
1. Rolling-average baseline: predict next cost = mean of previous months.
2. Logistic regression implemented from scratch (gradient descent) on
   cost/revenue ratio, growth, heavy flag and retry rate.
Data is synthetic; metrics describe this synthetic set only.
"""
import math


def _sigmoid(z):
    return 1 / (1 + math.exp(-max(-30, min(30, z))))


def build_rows(customers, monthly_costs, plans):
    """monthly_costs: {customer_id: {month: cost}} -> feature rows per month."""
    months = sorted({m for v in monthly_costs.values() for m in v})
    rows = []
    for c in customers:
        rev = plans[c["plan"]]["price_usd"]
        costs = [monthly_costs.get(c["customer_id"], {}).get(m, 0.0) for m in months]
        for i in range(2, len(months)):
            prev = costs[:i]
            rows.append({
                "customer_id": c["customer_id"], "month": months[i],
                "features": [prev[-1] / rev, sum(prev) / len(prev) / rev,
                             (prev[-1] - prev[-2]) / max(1.0, prev[-2]),
                             1.0 if c["heavy"] else 0.0],
                "prev_mean_cost": sum(prev) / len(prev),
                "actual_cost": costs[i], "revenue": rev,
                "label": int(costs[i] > rev)})
    return rows, months


def evaluate(customers, monthly_costs, plans):
    rows, months = build_rows(customers, monthly_costs, plans)
    test_month = months[-1]
    train = [r for r in rows if r["month"] < test_month]
    test = [r for r in rows if r["month"] == test_month]
    if not train or not test:
        return {"error": "not enough months"}
    # Baseline
    def metrics(pred_labels, pred_costs):
        tp = sum(p == 1 and r["label"] == 1 for p, r in zip(pred_labels, test))
        fp = sum(p == 1 and r["label"] == 0 for p, r in zip(pred_labels, test))
        fn = sum(p == 0 and r["label"] == 1 for p, r in zip(pred_labels, test))
        mae = sum(abs(pc - r["actual_cost"]) for pc, r in zip(pred_costs, test)) / len(test)
        return {"precision": round(tp / (tp + fp), 3) if tp + fp else None,
                "recall": round(tp / (tp + fn), 3) if tp + fn else None,
                "mae_cost_usd": round(mae, 2), "test_customers": len(test),
                "actual_overruns": sum(r["label"] for r in test)}
    base_labels = [int(r["prev_mean_cost"] > r["revenue"]) for r in test]
    baseline = metrics(base_labels, [r["prev_mean_cost"] for r in test])
    # Logistic regression from scratch
    dim = len(train[0]["features"])
    means = [sum(r["features"][j] for r in train) / len(train) for j in range(dim)]
    stds = [max(1e-9, (sum((r["features"][j] - means[j]) ** 2 for r in train)
                        / len(train)) ** 0.5) for j in range(dim)]

    def norm(f):
        return [(f[j] - means[j]) / stds[j] for j in range(dim)]
    w, b, lr = [0.0] * dim, 0.0, 0.1
    for _ in range(600):
        gw, gb = [0.0] * dim, 0.0
        for r in train:
            x = norm(r["features"])
            p = _sigmoid(sum(wj * xj for wj, xj in zip(w, x)) + b)
            err = p - r["label"]
            for j in range(dim):
                gw[j] += err * x[j] / len(train)
            gb += err / len(train)
        w = [wj - lr * g for wj, g in zip(w, gw)]
        b -= lr * gb
    probs = [_sigmoid(sum(wj * xj for wj, xj in zip(w, norm(r["features"]))) + b)
             for r in test]
    logistic = metrics([int(p >= 0.5) for p in probs],
                       [r["prev_mean_cost"] for r in test])
    at_risk = sorted(
        [{"customer_id": r["customer_id"], "overrun_probability": round(p, 3),
          "prev_mean_cost": round(r["prev_mean_cost"], 2), "revenue": r["revenue"]}
         for r, p in zip(test, probs)], key=lambda x: -x["overrun_probability"])[:8]
    return {"test_month": test_month, "train_rows": len(train),
            "features": ["last cost/revenue", "mean cost/revenue",
                         "cost growth", "heavy flag"],
            "baseline_rolling_average": baseline,
            "logistic_regression": logistic, "at_risk_next": at_risk,
            "note": "Synthetic data, chronological split, no future leakage. "
                    "Small test set: treat metrics as indicative only."}
