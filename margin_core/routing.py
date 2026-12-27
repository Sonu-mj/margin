"""Cost-quality model routing comparison on a SYNTHETIC labelled benchmark.

Real version would use LLMRouterBench pre-collected results (see
docs/research.md). Here task quality/cost per model are synthetic and
labelled as such; the comparison method is the real contribution.
"""
import random

MODELS = ["margin-mini", "margin-fast", "margin-reason"]
# Synthetic quality (0-1) by task difficulty and relative cost per task USD.
QUALITY = {  # difficulty: easy, medium, hard
    "margin-mini": [0.92, 0.71, 0.38],
    "margin-fast": [0.96, 0.88, 0.63],
    "margin-reason": [0.97, 0.94, 0.86],
}
COST_PER_TASK = {"margin-mini": 0.004, "margin-fast": 0.018, "margin-reason": 0.14}
DIFFICULTY_MIX = [0.55, 0.32, 0.13]


def compare(tasks=3000, seed=11):
    rng = random.Random(seed)
    task_list = []
    for _ in range(tasks):
        d = rng.choices([0, 1, 2], weights=DIFFICULTY_MIX)[0]
        task_list.append(d)

    def run(choose):
        cost = success = quality = 0.0
        for d in task_list:
            m = choose(d)
            cost += COST_PER_TASK[m]
            q = QUALITY[m][d]
            quality += q
            success += q  # expected successes
        return {"total_cost_usd": round(cost, 2),
                "avg_quality": round(quality / tasks, 3),
                "cost_per_success_usd": round(cost / success, 4) if success else None,
                "expected_success_rate": round(success / tasks, 3)}

    return {"tasks": tasks, "synthetic_benchmark": True,
            "strategies": {
                "always_cheapest": run(lambda d: "margin-mini"),
                "always_best": run(lambda d: "margin-reason"),
                "fixed_mid": run(lambda d: "margin-fast"),
                "difficulty_router": run(lambda d: MODELS[d]),
            },
            "note": "Synthetic quality/cost table. Method mirrors RouteLLM-style "
                    "routing evaluation; replace table with LLMRouterBench "
                    "results for real numbers."}
