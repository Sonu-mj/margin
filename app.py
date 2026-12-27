"""MARGIN server: Python standard library only.

Zero dependencies = fast cold start, tiny deploy, nothing to break.
All heavy computation is done once at startup and cached in memory;
scenario/RAG requests are small deterministic computations.
Run: python3 app.py  (PORT env, default 8000)
"""
import gzip
import json
import os
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse, parse_qs

from margin_core import data, economics, rag, simulator, risk, routing, recommend

ROOT = Path(__file__).parent
STATIC = ROOT / "static"
START = time.time()

# ---- compute once, cache forever (data is seeded/synthetic and static) ----
DS = data.dataset()
ECON = economics.customer_economics(DS["customers"], DS["usage"], DS["plans"], DS["rate_card"])
MONTHLY = economics.monthly_series(DS["customers"], DS["usage"], DS["plans"], DS["rate_card"])
LATEST = MONTHLY[-1]["month"]
ECON_LATEST = economics.customer_economics(
    DS["customers"], DS["usage"], DS["plans"], DS["rate_card"], month=LATEST)
INDEX = rag.ContractIndex(DS["documents"])
RETRIEVAL_EVAL = rag.evaluate_retrieval(INDEX)
CONTRADICTIONS = rag.detect_contradictions(DS["documents"])
_monthly_costs = {}
for e in DS["usage"]:
    cost, _ = economics.event_cost(e, DS["rate_card"])
    _monthly_costs.setdefault(e["customer_id"], {}).setdefault(e["month"], 0.0)
    _monthly_costs[e["customer_id"]][e["month"]] += cost
RISK = risk.evaluate(DS["customers"], _monthly_costs, DS["plans"])
ROUTING = routing.compare()
RECS = recommend.recommendations(ECON, MONTHLY)
CUSTOMER_BY_ID = {c["customer_id"]: c for c in ECON["customers"]}

API_CACHE = {}


def api_payload(path, qs):
    if path == "/api/overview":
        return {"totals": ECON["totals"], "monthly": MONTHLY, "plans": ECON["plans"],
                "latest_month": LATEST, "latest_totals": ECON_LATEST["totals"],
                "recommendations": RECS, "synthetic": True,
                "worst_customers": ECON["customers"][:6]}
    if path == "/api/customers":
        plan = qs.get("plan", [None])[0]
        rows = ECON["customers"]
        if plan:
            rows = [r for r in rows if r["plan"] == plan]
        return {"customers": rows, "synthetic": True}
    if path == "/api/customer":
        cid = qs.get("id", [""])[0]
        row = CUSTOMER_BY_ID.get(cid)
        if not row:
            return None
        monthly = [{"month": m, "cost": round(_monthly_costs.get(cid, {}).get(m, 0), 2),
                    "revenue": DS["plans"][row["plan"]]["price_usd"]}
                   for m in sorted(_monthly_costs.get(cid, {}))]
        return {"customer": row, "monthly": monthly, "synthetic": True}
    if path == "/api/experiments":
        return {"retrieval": RETRIEVAL_EVAL, "risk": RISK, "routing": ROUTING,
                "contradictions": CONTRADICTIONS, "synthetic": True}
    if path == "/api/documents":
        return {"documents": [{k: d[k] for k in
                                ("doc_id", "title", "customer_id", "plan", "model",
                                 "version", "effective_from", "effective_to")}
                               for d in DS["documents"]], "synthetic": True}
    if path == "/api/health":
        return {"status": "ok", "uptime_s": round(time.time() - START),
                "customers": len(DS["customers"]), "usage_events": len(DS["usage"]),
                "documents": len(DS["documents"]), "synthetic_data": True}
    return None


class Handler(BaseHTTPRequestHandler):
    server_version = "MARGIN/1.0"

    def log_message(self, *args):
        pass

    def _send(self, code, body, ctype, cache="no-store"):
        if isinstance(body, str):
            body = body.encode()
        headers = {"Content-Type": ctype, "Cache-Control": cache,
                   "X-Content-Type-Options": "nosniff"}
        if "gzip" in self.headers.get("Accept-Encoding", "") and len(body) > 600:
            body = gzip.compress(body, compresslevel=6)
            headers["Content-Encoding"] = "gzip"
        self.send_response(code)
        for k, v in headers.items():
            self.send_header(k, v)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _json(self, code, obj, cache="public, max-age=300"):
        self._send(code, json.dumps(obj, separators=(",", ":")),
                   "application/json", cache)

    def do_GET(self):
        url = urlparse(self.path)
        if url.path.startswith("/api/"):
            key = self.path
            if key not in API_CACHE or url.path == "/api/health":
                payload = api_payload(url.path, parse_qs(url.query))
                if payload is None:
                    return self._json(404, {"error": "not found"}, "no-store")
                API_CACHE[key] = payload
            return self._json(200, API_CACHE[key],
                              "no-store" if url.path == "/api/health"
                              else "public, max-age=300")
        name = "index.html" if url.path in ("/", "") else url.path.lstrip("/")
        if name not in ("index.html", "app.js", "style.css"):
            return self._send(404, "Not found", "text/plain")
        f = STATIC / name
        ctype = {"index.html": "text/html; charset=utf-8",
                 "app.js": "text/javascript", "style.css": "text/css"}[name]
        cache = "no-cache" if name == "index.html" else "public, max-age=86400"
        self._send(200, f.read_bytes(), ctype, cache)

    def do_POST(self):
        url = urlparse(self.path)
        try:
            length = min(int(self.headers.get("Content-Length", 0)), 65536)
            body = json.loads(self.rfile.read(length) or b"{}")
        except (ValueError, json.JSONDecodeError):
            return self._json(400, {"error": "invalid JSON"}, "no-store")
        try:
            if url.path == "/api/scenario":
                monthly_rows = [{"revenue": r["revenue"], "cost": r["cost"],
                                 "heavy": r["heavy"]}
                                for r in ECON_LATEST["customers"]]
                allowed = {"price_change_pct", "customer_growth_pct",
                           "usage_change_pct", "heavy_share_pct", "cache_hit_pct",
                           "retry_change_pct", "model_price_change_pct", "seed"}
                params = {k: float(v) for k, v in body.items() if k in allowed}
                if "seed" in params:
                    params["seed"] = int(params["seed"])
                return self._json(200, simulator.simulate(monthly_rows, **params),
                                  "no-store")
            if url.path == "/api/ask":
                q = str(body.get("question", "")).strip()[:500]
                if not q:
                    return self._json(400, {"error": "question required"}, "no-store")
                return self._json(200, INDEX.answer(
                    q, as_of=body.get("as_of") or None,
                    customer_id=body.get("customer_id") or None,
                    plan=body.get("plan") or None,
                    model=body.get("model") or None), "no-store")
        except (ValueError, TypeError) as exc:
            return self._json(400, {"error": str(exc)}, "no-store")
        return self._json(404, {"error": "not found"}, "no-store")


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8000"))
    print(f"MARGIN listening on :{port} "
          f"({len(DS['customers'])} synthetic customers, "
          f"{len(DS['usage'])} usage events)")
    ThreadingHTTPServer(("0.0.0.0", port), Handler).serve_forever()
