"""Contract-aware RAG, retrieval-only by default (no paid API, no LLM needed).

Hybrid retrieval implemented from scratch so it is explainable:
- BM25 keyword score (exact terms like model names, dates, percentages)
- TF-IDF cosine score (wording overlap / semantic-ish similarity)
- Effective-date, customer, plan and model metadata filtering BEFORE ranking,
  so an expired discount or a future amendment can never be cited for a
  historical question.
Answers are extractive: the system quotes retrieved clauses with citations
and says "insufficient information" below a score threshold instead of
inventing an answer. An LLM generator can be plugged in later; money values
must still come from economics.py, never from generated text.
"""
import math
import re
from collections import Counter

STOP = set("the a an and or of to in for on is are be with at by from as it this that".split())
TOKEN = re.compile(r"[a-z0-9][a-z0-9\-]*")


def tokens(text):
    return [t for t in TOKEN.findall(text.lower()) if t not in STOP and len(t) > 1]


def chunk_document(doc, max_words=60):
    """Clause-aware chunking: split on sentences, pack to ~60 words, keep metadata."""
    sentences = re.split(r"(?<=[.;])\s+", doc["text"].strip())
    chunks, buf = [], []
    for s in sentences:
        if buf and len(" ".join(buf).split()) + len(s.split()) > max_words:
            chunks.append(" ".join(buf))
            buf = []
        buf.append(s)
    if buf:
        chunks.append(" ".join(buf))
    return [{"chunk_id": f"{doc['doc_id']}#{i+1}", "doc_id": doc["doc_id"],
             "title": doc["title"], "text": c, "customer_id": doc["customer_id"],
             "plan": doc["plan"], "model": doc["model"], "version": doc["version"],
             "effective_from": doc["effective_from"], "effective_to": doc["effective_to"]}
            for i, c in enumerate(chunks)]


class ContractIndex:
    def __init__(self, documents):
        self.chunks = [c for d in documents for c in chunk_document(d)]
        self.documents = documents
        self._tf = [Counter(tokens(c["text"] + " " + c["title"])) for c in self.chunks]
        self._len = [sum(t.values()) or 1 for t in self._tf]
        self._avg_len = sum(self._len) / max(1, len(self._len))
        df = Counter()
        for t in self._tf:
            df.update(t.keys())
        n = len(self.chunks)
        self._idf = {t: math.log(1 + (n - d + 0.5) / (d + 0.5)) for t, d in df.items()}
        self._vec = []
        for t in self._tf:
            v = {w: (1 + math.log(c)) * self._idf.get(w, 0) for w, c in t.items()}
            norm = math.sqrt(sum(x * x for x in v.values())) or 1
            self._vec.append({w: x / norm for w, x in v.items()})

    def _eligible(self, chunk, as_of, customer_id, plan, model):
        if as_of:
            if chunk["effective_from"] and as_of < chunk["effective_from"]:
                return False
            if chunk["effective_to"] and as_of > chunk["effective_to"]:
                return False
        if customer_id and chunk["customer_id"] not in (None, customer_id):
            return False
        if plan and chunk["plan"] not in (None, plan):
            return False
        if model and chunk["model"] not in (None, model):
            return False
        return True

    def search(self, query, as_of=None, customer_id=None, plan=None, model=None,
               top_k=4, mode="hybrid"):
        q = tokens(query)
        if not q:
            return []
        qv = {w: self._idf.get(w, 0) for w in set(q)}
        qnorm = math.sqrt(sum(x * x for x in qv.values())) or 1
        qv = {w: x / qnorm for w, x in qv.items()}
        scored = []
        for i, chunk in enumerate(self.chunks):
            if not self._eligible(chunk, as_of, customer_id, plan, model):
                continue
            bm25 = 0.0
            for w in q:
                f = self._tf[i].get(w, 0)
                if f:
                    bm25 += self._idf.get(w, 0) * f * 2.2 / (
                        f + 1.2 * (0.25 + 0.75 * self._len[i] / self._avg_len))
            cosine = sum(qv[w] * self._vec[i].get(w, 0) for w in qv)
            scored.append([chunk, bm25, cosine])
        if not scored:
            return []
        for s in scored:
            # Absolute scaling (not max-normalised) so weak matches stay weak
            # and the missing-information threshold can actually trigger.
            nb, nc = min(1.0, s[1] / 6.0), s[2]
            s.append({"keyword": nb, "semantic": nc,
                      "hybrid": 0.55 * nb + 0.45 * nc}[mode])
        scored.sort(key=lambda s: -s[3])
        return [{"chunk_id": s[0]["chunk_id"], "doc_id": s[0]["doc_id"],
                 "title": s[0]["title"], "text": s[0]["text"],
                 "effective_from": s[0]["effective_from"],
                 "effective_to": s[0]["effective_to"], "version": s[0]["version"],
                 "score": round(s[3], 4), "bm25": round(s[1], 3),
                 "tfidf_cosine": round(s[2], 4),
                 "citation": f"[{s[0]['doc_id']} v{s[0]['version']}, "
                             f"effective {s[0]['effective_from']}"
                             f"{' to ' + s[0]['effective_to'] if s[0]['effective_to'] else ' onwards'}]"}
                for s in scored[:top_k] if s[3] > 0]

    def answer(self, query, as_of=None, customer_id=None, plan=None, model=None):
        hits = self.search(query, as_of, customer_id, plan, model)
        strong = [h for h in hits if h["score"] >= 0.18]
        if not strong:
            return {"answer": "Insufficient information in the contract documents "
                              "for this question, customer and date. Human review needed.",
                    "citations": [], "hits": hits, "grounded": False,
                    "mode": "retrieval-only (no LLM)"}
        lines = [f"{h['text']} {h['citation']}" for h in strong[:3]]
        return {"answer": " ".join(lines), "citations": [h["citation"] for h in strong[:3]],
                "hits": hits, "grounded": True, "mode": "retrieval-only (no LLM)",
                "structured": extract_parameters(strong)}


def extract_parameters(hits):
    """Validated structured extraction: only numbers literally in cited text."""
    out = {"discounts_pct": [], "prices_usd": [], "dates": []}
    for h in hits:
        out["discounts_pct"] += [float(x) for x in
                                 re.findall(r"(\d+(?:\.\d+)?)\s*percent discount", h["text"])]
        out["prices_usd"] += [float(x) for x in
                              re.findall(r"(\d+(?:\.\d+)?)\s*USD", h["text"])]
        if h["effective_to"]:
            out["dates"].append(h["effective_to"])
    return out


def detect_contradictions(documents):
    """Same customer+model, overlapping dates, different discount = contradiction."""
    found = []
    docs = [d for d in documents if d["customer_id"] and "discount" in d["text"].lower()]
    for i, a in enumerate(docs):
        for b in docs[i + 1:]:
            if (a["customer_id"], a["model"]) != (b["customer_id"], b["model"]):
                continue
            overlap = not ((a["effective_to"] and a["effective_to"] < b["effective_from"]) or
                           (b["effective_to"] and b["effective_to"] < a["effective_from"]))
            da = re.findall(r"(\d+)\s*percent", a["text"])
            db = re.findall(r"(\d+)\s*percent", b["text"])
            if overlap and da and db and da[0] != db[0]:
                found.append({"customer_id": a["customer_id"], "model": a["model"],
                              "docs": [a["doc_id"], b["doc_id"]],
                              "detail": f"overlapping discounts {da[0]}% vs {db[0]}%, human review"})
    return found


# Labelled evaluation set: question -> expected doc in top-3.
EVAL_SET = [
    ("What discount does Synthetic Customer 07 get on margin-reason?", "2026-06-01", "CUST-007", "DOC-006"),
    ("What discount applies to customer 07 after October 2026?", "2026-11-01", "CUST-007", "DOC-007"),
    ("How much included processing cost does Growth plan have?", "2026-06-01", None, "DOC-001"),
    ("What happens if processing cost exceeds twice the included cost?", "2026-06-01", None, "DOC-009"),
    ("How are cached input tokens billed?", "2026-06-01", None, "DOC-010"),
    ("What is the margin-reason output price after July amendment?", "2026-08-01", None, "DOC-005"),
    ("Is reasoning model included on Starter plan?", "2026-06-01", None, "DOC-002"),
    ("Price protection for Scale customers how long?", "2026-06-01", None, "DOC-008"),
]


def evaluate_retrieval(index):
    results = {}
    for mode in ("keyword", "semantic", "hybrid"):
        hits_at_3, rr = 0, 0.0
        for q, as_of, cust, expected in EVAL_SET:
            hits = index.search(q, as_of=as_of, customer_id=cust, top_k=3, mode=mode)
            ids = [h["doc_id"] for h in hits]
            if expected in ids:
                hits_at_3 += 1
                rr += 1 / (ids.index(expected) + 1)
        results[mode] = {"hit_rate_at_3": round(hits_at_3 / len(EVAL_SET), 3),
                         "mrr": round(rr / len(EVAL_SET), 3), "queries": len(EVAL_SET)}
    return results
