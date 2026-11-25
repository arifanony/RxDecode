"""RAG retrieval (M3R, FR-18..FR-22).

Corpus chunks are built from the versioned dataset records so every
chunk traces to a source record (FR-18). Retrieval modes:
  - vector-only (cosine over embeddings)
  - hybrid: SQLite FTS5 BM25 fused with vector ranks via RRF (FR-20)
  - optional cross-encoder rerank of the top-20 (FR-21)
The shipped configuration is whatever evaluation/benchmark_retrieval.py
measured and recorded in evaluation/retrieval_config.json (FR-22).

Embedders: HashEmbedder is a deterministic, dependency-free stand-in
used for tests and as the keyless/offline fallback; real models load
through SentenceTransformerEmbedder when sentence-transformers and the
model weights are available.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
import sqlite3
from pathlib import Path

import numpy as np

from .data import DATA_DIR, Dataset

CONFIG_PATH = DATA_DIR.parent / "evaluation" / "retrieval_config.json"
_TOKEN = re.compile(r"[a-z0-9]+")


def tokens(text: str) -> list[str]:
    return _TOKEN.findall(text.lower())


# ---------------------------------------------------------------- corpus
def build_corpus(dataset: Dataset) -> list[dict]:
    """One chunk per catalogue generic, brand, and interaction record."""
    chunks: list[dict] = []
    for g in dataset.generics.values():
        if g.get("context_drug"):
            text = f"{g['name']} is a {g['class_label']} medicine."
        else:
            h = g["handling"]
            text = (f"{g['name']} ({g['class_label']}). Mechanism: {g['mechanism']} "
                    f"Absorption: {h['absorption']} Metabolism: {h['metabolism']} "
                    f"Excretion: {h['excretion']} "
                    f"Common side effects: {', '.join(g['side_effects'])}.")
        chunks.append({"id": f"gen_{g['id']}", "record_id": g["id"],
                       "kind": "generic", "text": text, "source": g["source"]})
    for b in dataset.brands.values():
        comp = ", ".join(f"{dataset.substance(c['generic'])['name']} {c['strength']}"
                         for c in b["components"])
        chunks.append({"id": f"brand_{b['id']}", "record_id": b["id"], "kind": "brand",
                       "text": f"{b['brand']} ({b.get('company', '')}) is an Indian brand "
                               f"containing {comp}. Form: {b.get('form', '')}.",
                       "source": b["source"]})
    for r in dataset.interactions:
        if r["type"] == "context_flag":
            text = (f"Context flag for {r['applies_to']} with {r['trigger']}: "
                    f"{r['mechanism']} Management: {r['management']}")
            chunks.append({"id": f"rec_{r['id']}", "record_id": r["id"],
                           "kind": "context_flag", "text": text, "source": r["source"]})
        else:
            chunks.append({"id": f"rec_{r['id']}", "record_id": r["id"],
                           "kind": r["type"],
                           "text": f"Interaction between {r['a']} and {r['b']}: "
                                   f"severity {r['severity']}. {r['mechanism']} "
                                   f"Management: {r['management']}",
                           "source": r["source"]})
    return chunks


# ---------------------------------------------------------------- embedders
class HashEmbedder:
    """Deterministic hashed-token embedder (tests / offline fallback)."""

    name = "hash-embedder (offline fallback, not a benchmark candidate)"
    dim = 384

    def encode(self, texts: list[str], is_query: bool = False) -> np.ndarray:
        out = np.zeros((len(texts), self.dim), dtype=np.float32)
        for i, text in enumerate(texts):
            for tok in tokens(text):
                h = int(hashlib.md5(tok.encode()).hexdigest(), 16)
                out[i, h % self.dim] += 1.0
        norms = np.linalg.norm(out, axis=1, keepdims=True)
        return out / np.maximum(norms, 1e-9)


class SentenceTransformerEmbedder:
    """Wraps a sentence-transformers model with its query/passage prefixes."""

    PREFIXES = {
        "intfloat/e5-small-v2": ("query: ", "passage: "),
        "BAAI/bge-small-en-v1.5": ("Represent this sentence for searching relevant passages: ", ""),
    }

    def __init__(self, model_name: str):
        from sentence_transformers import SentenceTransformer
        self.name = model_name
        self.model = SentenceTransformer(model_name)
        self.q_prefix, self.p_prefix = self.PREFIXES.get(model_name, ("", ""))

    def encode(self, texts: list[str], is_query: bool = False) -> np.ndarray:
        prefix = self.q_prefix if is_query else self.p_prefix
        vecs = self.model.encode([prefix + t for t in texts],
                                 normalize_embeddings=True, show_progress_bar=False)
        return np.asarray(vecs, dtype=np.float32)


# ---------------------------------------------------------------- index
class RetrievalIndex:
    def __init__(self, chunks: list[dict], embedder):
        self.chunks = chunks
        self.embedder = embedder
        self.vectors = embedder.encode([c["text"] for c in chunks])
        self.fts = sqlite3.connect(":memory:", check_same_thread=False)
        self.fts.execute("CREATE VIRTUAL TABLE chunks USING fts5(id UNINDEXED, text)")
        self.fts.executemany("INSERT INTO chunks (id, text) VALUES (?, ?)",
                             [(c["id"], c["text"]) for c in chunks])
        self._pos = {c["id"]: i for i, c in enumerate(chunks)}

    # -- vector-only --
    def vector_search(self, query: str, top_k: int = 20) -> list[tuple[str, float]]:
        q = self.embedder.encode([query], is_query=True)[0]
        scores = self.vectors @ q
        order = np.argsort(-scores)[:top_k]
        return [(self.chunks[i]["id"], float(scores[i])) for i in order]

    # -- lexical (FTS5 BM25) --
    def lexical_search(self, query: str, top_k: int = 20) -> list[tuple[str, float]]:
        terms = [t for t in tokens(query) if len(t) > 2]
        if not terms:
            return []
        match = " OR ".join(f'"{t}"' for t in terms)
        try:
            rows = self.fts.execute(
                "SELECT id, rank FROM chunks WHERE chunks MATCH ? ORDER BY rank LIMIT ?",
                (match, top_k)).fetchall()
        except sqlite3.OperationalError:
            return []
        return [(row[0], float(row[1])) for row in rows]

    # -- hybrid RRF (FR-20) --
    def hybrid_search(self, query: str, top_k: int = 20, rrf_k: int = 60) -> list[tuple[str, float]]:
        fused: dict[str, float] = {}
        for ranking in (self.vector_search(query, 50), self.lexical_search(query, 50)):
            for rank, (cid, _score) in enumerate(ranking):
                fused[cid] = fused.get(cid, 0.0) + 1.0 / (rrf_k + rank + 1)
        return sorted(fused.items(), key=lambda kv: -kv[1])[:top_k]

    def search(self, query: str, mode: str = "hybrid", top_k: int = 5) -> list[dict]:
        if mode == "vector":
            hits = self.vector_search(query, top_k)
        elif mode == "lexical":
            hits = self.lexical_search(query, top_k)
        else:
            hits = self.hybrid_search(query, top_k)
        return [{**self.chunks[self._pos[cid]], "score": score} for cid, score in hits]


class CrossEncoderReranker:
    """FR-21 reranker; only constructed when the experiment adopts it."""

    def __init__(self, model_name: str = "cross-encoder/ms-marco-MiniLM-L-6-v2"):
        from sentence_transformers import CrossEncoder
        self.model = CrossEncoder(model_name)

    def rerank(self, query: str, hits: list[dict], top_k: int = 5) -> list[dict]:
        if not hits:
            return hits
        scores = self.model.predict([(query, h["text"]) for h in hits])
        ranked = sorted(zip(hits, scores), key=lambda hs: -float(hs[1]))
        return [{**h, "score": float(s)} for h, s in ranked[:top_k]]


# ---------------------------------------------------------------- metrics
def evaluate_rankings(ranked_ids_per_query: list[list[str]],
                      relevant_per_query: list[set[str]]) -> dict:
    """Hit@1, Hit@5, MRR over a frozen evaluation set."""
    n = len(ranked_ids_per_query)
    hit1 = hit5 = 0
    rr_total = 0.0
    for ranked, relevant in zip(ranked_ids_per_query, relevant_per_query):
        if ranked and ranked[0] in relevant:
            hit1 += 1
        if any(r in relevant for r in ranked[:5]):
            hit5 += 1
        for i, rid in enumerate(ranked):
            if rid in relevant:
                rr_total += 1.0 / (i + 1)
                break
    return {"hit@1": round(hit1 / n, 4), "hit@5": round(hit5 / n, 4),
            "mrr": round(rr_total / n, 4), "queries": n}


def load_config() -> dict:
    if CONFIG_PATH.exists():
        return json.loads(CONFIG_PATH.read_text())
    return {"embedding_model": HashEmbedder.name, "mode": "hybrid",
            "reranker": False, "note": "benchmark not run yet; offline fallback config"}


def sqrt_norm(v: float) -> float:  # tiny helper kept for parity with MLP code style
    return math.sqrt(max(v, 0.0))
