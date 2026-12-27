"""Real-data ingestion: GitHub Copilot Coding Agent traces (CC-BY).

Source: Azure/AzurePublicDataset, release ghcp-coding-agent-2026.
Each shard line is one anonymized agent session:
  {session_id, date, turns: [{llm_calls: [{model, result, tokens:
   {prompt, completion, cached, ...}}], tool_batches: [...]}]}

Honesty rules enforced here:
- Trace fields (sessions, calls, tokens, cache, tool failures) are REAL.
- The traces contain no revenue, contracts or prices. Any money figure
  needs a pricing overlay, which is SYNTHETIC and labelled as such in
  every output dict ("pricing_overlay": "synthetic").
- Null token counts exist in the real data (280 of 8,281 calls in our
  300-session slice); they are counted and excluded, never invented.
- Our committed sample is the first 300 sessions of shard-0000 on
  2026-06-06, streamed without downloading the full release. It is a
  convenience slice, not a random sample; do not generalise from it.

Fetch more with scripts/fetch_copilot_sample.py (streaming, bounded).
"""
import gzip
import json
import statistics
from collections import Counter

# Synthetic pricing overlay (USD per 1M tokens), illustrative only.
# Anonymized trace models cannot be matched to real provider prices.
SYNTHETIC_OVERLAY = {"input": 1.00, "output": 5.00, "cached_input": 0.10}


class SchemaError(ValueError):
    pass


def validate_session(row):
    """Raise SchemaError unless row matches the published trace schema."""
    if not isinstance(row, dict):
        raise SchemaError("session is not an object")
    for key in ("session_id", "date", "turns"):
        if key not in row:
            raise SchemaError(f"missing {key}")
    if not isinstance(row["turns"], list):
        raise SchemaError("turns is not a list")
    for turn in row["turns"]:
        for call in turn.get("llm_calls", []):
            if "model" not in call or "tokens" not in call:
                raise SchemaError("llm_call missing model/tokens")
            for k in ("prompt", "completion", "cached"):
                v = call["tokens"].get(k)
                if v is not None and (not isinstance(v, int) or v < 0):
                    raise SchemaError(f"bad token count {k}={v!r}")
    return row


def iter_sessions(path):
    """Yield validated sessions from a .jsonl or .jsonl.gz shard/sample."""
    opener = gzip.open if str(path).endswith(".gz") else open
    with opener(path, "rt", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                yield validate_session(json.loads(line))


def session_aggregate(row):
    """One derived row per session: real counts only, no money."""
    calls = [c for t in row["turns"] for c in t.get("llm_calls", [])]
    tools = [f for t in row["turns"] for b in t.get("tool_batches", [])
             for f in b.get("function_calls", [])]
    def total(key):
        return sum(c["tokens"].get(key) or 0 for c in calls)
    return {
        "session_id": row["session_id"], "date": row["date"],
        "turns": len(row["turns"]), "llm_calls": len(calls),
        "tool_calls": len(tools),
        "tool_failures": sum(1 for f in tools if f.get("status") != 1),
        "failed_calls": sum(1 for c in calls if c.get("result") != "Success"),
        "null_token_calls": sum(1 for c in calls
                                if c["tokens"].get("prompt") is None),
        "prompt_tokens": total("prompt"),
        "completion_tokens": total("completion"),
        "cached_tokens": total("cached"),
        "models": sorted({c["model"] for c in calls}),
        "source": "real trace (CC-BY), derived aggregate",
    }


def summarise(sessions):
    """Economics-shaped summary: real usage, synthetic-priced overlay."""
    agg = [session_aggregate(s) for s in sessions]
    if not agg:
        raise SchemaError("no sessions")
    prompt = sum(a["prompt_tokens"] for a in agg)
    cached = sum(a["cached_tokens"] for a in agg)
    completion = sum(a["completion_tokens"] for a in agg)
    r = SYNTHETIC_OVERLAY
    cost = ((prompt - cached) * r["input"] + cached * r["cached_input"]
            + completion * r["output"]) / 1_000_000
    no_cache = (prompt * r["input"] + completion * r["output"]) / 1_000_000
    per_session = sorted(a["prompt_tokens"] + a["completion_tokens"]
                         for a in agg)
    models = Counter(m for a in agg for m in a["models"])
    return {
        "sessions": len(agg),
        "llm_calls": sum(a["llm_calls"] for a in agg),
        "tool_calls": sum(a["tool_calls"] for a in agg),
        "tool_failure_rate": round(
            sum(a["tool_failures"] for a in agg)
            / max(1, sum(a["tool_calls"] for a in agg)), 4),
        "null_token_calls": sum(a["null_token_calls"] for a in agg),
        "prompt_tokens": prompt, "completion_tokens": completion,
        "cached_share_of_prompt": round(cached / prompt, 4) if prompt else None,
        "tokens_per_session_median": statistics.median(per_session),
        "tokens_per_session_p90": per_session[int(0.9 * len(per_session))],
        "tokens_per_session_max": per_session[-1],
        "distinct_models": len(models),
        "usage_source": "real GitHub Copilot agent traces, CC-BY, "
                        "first-300 slice of 2026-06-06 shard-0000",
        "pricing_overlay": "synthetic (illustrative USD/1M tokens; "
                           "anonymized models have no real price)",
        "overlay_cost_usd": round(cost, 2),
        "overlay_cost_per_session_usd": round(cost / len(agg), 4),
        "overlay_cache_savings_usd": round(no_cache - cost, 4),
    }
