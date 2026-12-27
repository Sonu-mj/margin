"""Seeded SYNTHETIC demo data. No real customers, contracts or revenue.

Generation is deterministic (seed 42) so every number in the UI and tests is
reproducible. Real usage traces (see docs/research.md) can replace
``generate_usage`` later without changing the economics engine.
"""
import random
from dataclasses import dataclass, asdict

PLANS = {
    "Starter": {"price_usd": 49, "included_cost_usd": 30},
    "Growth": {"price_usd": 199, "included_cost_usd": 120},
    "Scale": {"price_usd": 799, "included_cost_usd": 480},
}
# Illustrative synthetic rate card, USD per 1M tokens. Not a real provider quote.
RATE_CARD = {
    "margin-mini": {"input": 0.10, "output": 0.60, "cached_input": 0.01},
    "margin-fast": {"input": 0.30, "output": 2.50, "cached_input": 0.03},
    "margin-reason": {"input": 3.00, "output": 15.00, "cached_input": 0.30},
}
MONTHS = ["2026-07", "2026-08", "2026-09", "2026-10", "2026-11", "2026-12"]
WORKFLOWS = ["support-agent", "coding-agent", "research-agent", "doc-agent"]


@dataclass
class Customer:
    customer_id: str
    name: str
    plan: str
    seats: int
    heavy: bool
    synthetic: bool = True


def generate_customers(n=40, seed=42):
    rng = random.Random(seed)
    customers = []
    for i in range(1, n + 1):
        plan = rng.choices(list(PLANS), weights=[0.5, 0.35, 0.15])[0]
        customers.append(Customer(
            customer_id=f"CUST-{i:03d}", name=f"Synthetic Customer {i:02d}",
            plan=plan, seats=rng.randint(1, 25), heavy=rng.random() < 0.18))
    return customers


def generate_usage(customers, seed=42):
    """Monthly aggregated usage events per customer/workflow/model.

    Heavy customers on flat plans are deliberately present: that is the
    margin-destruction pattern MARGIN exists to detect.
    """
    rng = random.Random(seed + 1)
    events = []
    eid = 0
    base_sessions = {"Starter": 130, "Growth": 520, "Scale": 2300}
    for c in customers:
        growth = rng.uniform(0.01, 0.08)
        for mi, month in enumerate(MONTHS):
            sessions = base_sessions[c.plan] * c.seats ** 0.55
            sessions *= (1 + growth) ** mi
            if c.heavy:
                sessions *= rng.uniform(2.6, 4.2)
            sessions = max(10, int(sessions * rng.uniform(0.85, 1.18)))
            for wf in WORKFLOWS:
                share = rng.uniform(0.1, 0.45)
                s = int(sessions * share)
                if s <= 0:
                    continue
                # Reasoning model share grows over time: cost drift.
                reason_share = min(0.45, 0.10 + 0.035 * mi + rng.uniform(0, 0.06))
                for model, mshare in [("margin-mini", 0.35),
                                      ("margin-fast", max(0.05, 0.65 - reason_share)),
                                      ("margin-reason", reason_share)]:
                    ms = int(s * mshare)
                    if ms <= 0:
                        continue
                    eid += 1
                    retries = int(ms * rng.uniform(0.02, 0.16))
                    calls = ms * rng.randint(4, 11) + retries * 3
                    inp = int(calls * rng.uniform(3500, 9500))
                    cached = int(inp * rng.uniform(0.45, 0.88))
                    out = int(calls * rng.uniform(220, 750))
                    success = int(ms * rng.uniform(0.72, 0.97))
                    events.append({
                        "event_id": f"EV-{eid:06d}", "customer_id": c.customer_id,
                        "month": month, "workflow": wf, "model": model,
                        "sessions": ms, "llm_calls": calls, "retries": retries,
                        "input_tokens": inp, "cached_input_tokens": cached,
                        "output_tokens": out, "successful_sessions": success,
                        "synthetic": True})
    return events


# Synthetic contract / pricing documents for contract-aware RAG.
DOCUMENTS = [
    {"doc_id": "DOC-001", "title": "Growth Plan Subscription Policy v2",
     "customer_id": None, "plan": "Growth", "model": None, "version": 2,
     "effective_from": "2026-01-01", "effective_to": None,
     "text": "Growth plan costs 199 USD per month. The plan includes AI processing "
             "cost up to 120 USD per month. Usage above the included processing "
             "cost is billed as overage at the standard rate card. Unlimited "
             "agent sessions are permitted subject to fair use review."},
    {"doc_id": "DOC-002", "title": "Starter Plan Subscription Policy v1",
     "customer_id": None, "plan": "Starter", "model": None, "version": 1,
     "effective_from": "2026-01-01", "effective_to": None,
     "text": "Starter plan costs 49 USD per month and includes AI processing cost "
             "up to 30 USD per month. Reasoning model margin-reason is not "
             "included on Starter and is billed at full rate card price."},
    {"doc_id": "DOC-003", "title": "Scale Plan Subscription Policy v3",
     "customer_id": None, "plan": "Scale", "model": None, "version": 3,
     "effective_from": "2026-01-01", "effective_to": None,
     "text": "Scale plan costs 799 USD per month and includes AI processing cost "
             "up to 480 USD per month. Scale customers receive priority routing "
             "and a quarterly margin review."},
    {"doc_id": "DOC-004", "title": "Rate Card 2026 H1",
     "customer_id": None, "plan": None, "model": None, "version": 1,
     "effective_from": "2026-01-01", "effective_to": "2026-06-30",
     "text": "Standard rate card first half 2026. margin-mini input 0.10 output "
             "0.60 USD per million tokens. margin-fast input 0.30 output 2.50. "
             "margin-reason input 3.00 output 15.00. Cached input tokens are "
             "billed at ten percent of the input price."},
    {"doc_id": "DOC-005", "title": "Rate Card 2026 H2 Amendment",
     "customer_id": None, "plan": None, "model": "margin-reason", "version": 2,
     "effective_from": "2026-07-01", "effective_to": None,
     "text": "Amendment effective 1 July 2026. margin-reason output price rises "
             "to 18.00 USD per million tokens for customers without a price "
             "protection clause. All other model prices are unchanged. This "
             "amendment supersedes the first half rate card for margin-reason."},
    {"doc_id": "DOC-006", "title": "Customer CUST-007 Negotiated Discount Agreement",
     "customer_id": "CUST-007", "plan": "Growth", "model": "margin-reason",
     "version": 1, "effective_from": "2026-03-01", "effective_to": "2026-09-30",
     "text": "Synthetic Customer 07 receives a 40 percent discount on "
             "margin-reason processing. The discount expires on 30 September "
             "2026 and does not renew automatically. After expiry standard rate "
             "card pricing applies."},
    {"doc_id": "DOC-007", "title": "Customer CUST-007 Discount Extension Addendum",
     "customer_id": "CUST-007", "plan": "Growth", "model": "margin-reason",
     "version": 2, "effective_from": "2026-10-01", "effective_to": "2026-12-31",
     "text": "Addendum: the margin-reason discount for Synthetic Customer 07 is "
             "extended at 25 percent until 31 December 2026. The earlier 40 "
             "percent discount ended on 30 September 2026."},
    {"doc_id": "DOC-008", "title": "Price Protection Clause Template",
     "customer_id": None, "plan": "Scale", "model": None, "version": 1,
     "effective_from": "2026-01-01", "effective_to": None,
     "text": "Scale customers with price protection keep the rate card in force "
             "at contract signature for twelve months. Provider price increases "
             "during the protection period do not change their processing cost."},
    {"doc_id": "DOC-009", "title": "Fair Use and Heavy User Policy",
     "customer_id": None, "plan": None, "model": None, "version": 1,
     "effective_from": "2026-01-01", "effective_to": None,
     "text": "If a customer's monthly AI processing cost exceeds twice the "
             "included processing cost for two consecutive months, the account "
             "is flagged for fair use review and may be moved to usage based "
             "billing with thirty days notice."},
    {"doc_id": "DOC-010", "title": "Cache Billing Policy",
     "customer_id": None, "plan": None, "model": None, "version": 1,
     "effective_from": "2026-01-01", "effective_to": None,
     "text": "Cached input tokens are billed at ten percent of the standard "
             "input price for every model. Cache savings are reported "
             "separately and never counted as revenue."},
]


def dataset():
    customers = generate_customers()
    return {"customers": [asdict(c) for c in customers],
            "usage": generate_usage(customers),
            "plans": PLANS, "rate_card": RATE_CARD, "documents": DOCUMENTS,
            "synthetic": True}
