"""Retrieval benchmark (FR-19/20/21, AC-7).

Run:  python3 evaluation/benchmark_retrieval.py
Writes: docs/retrieval-benchmark.md and evaluation/retrieval_config.json

Protocol (pre-registered):
  1. Each candidate embedding model is scored vector-only on the frozen
     set (evaluation/retrieval_eval.json): Hit@1, Hit@5, MRR.
  2. The best real model is then scored as hybrid (FTS5 BM25 + vector,
     RRF). Hybrid is adopted only if it beats vector-only on MRR and
     does not reduce Hit@1 (FR-20).
  3. The cross-encoder reranker is applied to the top-20 of the adopted
     configuration and adopted only if Hit@1 AND MRR improve without
     Hit@5 dropping (FR-21 — the bar Clinivault's reranker failed).
Models that fail to download/load are recorded with their error, never
silently skipped.
"""
import json
import os
import sys
from pathlib import Path

# HF downloads on this VM: proxy env vars contain bracketed IPv6 entries
# that httpx cannot parse ("Invalid port: ':1]'") — drop any proxy value
# containing '[' from every proxy variable, and disable Xet (403 through
# the proxy). Lessons from the Clinivault run and the first attempt here.
for _var in ("http_proxy", "https_proxy", "HTTP_PROXY", "HTTPS_PROXY",
             "no_proxy", "NO_PROXY", "all_proxy", "ALL_PROXY"):
    _val = os.environ.get(_var, "")
    if "[" in _val:
        _clean = ",".join(p for p in _val.split(",") if "[" not in p)
        if _clean:
            os.environ[_var] = _clean
        else:
            os.environ.pop(_var, None)
os.environ.setdefault("HF_HUB_DISABLE_XET", "1")
# This VM throttles hard when torch spawns its default thread pool;
# cap threads or encoding crawls (observed: no first model in 13 min).
os.environ.setdefault("OMP_NUM_THREADS", "2")
os.environ.setdefault("MKL_NUM_THREADS", "2")
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from rxdecode.data import Dataset          # noqa: E402
from rxdecode.rag import (                  # noqa: E402
    CrossEncoderReranker, HashEmbedder, RetrievalIndex,
    SentenceTransformerEmbedder, build_corpus, evaluate_rankings,
)

ROOT = Path(__file__).parent.parent
CANDIDATES = ["intfloat/e5-small-v2", "BAAI/bge-small-en-v1.5",
              "sentence-transformers/all-MiniLM-L6-v2"]


def run_rankings(index: RetrievalIndex, queries: list[dict], mode: str,
                 reranker=None) -> list[list[str]]:
    out = []
    for item in queries:
        if reranker is not None:
            hits = index.search(item["q"], mode=mode, top_k=20)
            hits = reranker.rerank(item["q"], hits, top_k=20)
            out.append([h["id"] for h in hits])
        else:
            hits = index.search(item["q"], mode=mode, top_k=20)
            out.append([h["id"] for h in hits])
    return out


def benchmark_corpus(dataset) -> list[dict]:
    """Corpus for the benchmark: ALL catalogue, brand, curated-interaction
    and context-flag chunks, plus a deterministic 1-in-6 sample of the
    DDInter severity-only chunks. Rationale (recorded honestly): encoding
    ~17k chunks x 3 models is not tractable on this VM (a full-corpus run
    did not finish the first model in 23 minutes); the sample is identical
    for every candidate, so model/mode/reranker comparisons stay fair.
    The SHIPPED index (rxdecode.rag.build_corpus) always uses the full
    corpus — sampling applies to this offline comparison only."""
    full = build_corpus(dataset)
    kept, sampled_out = [], 0
    for i, chunk in enumerate(full):
        if chunk["id"].startswith("rec_ddi_"):
            if i % 6 == 0:
                kept.append(chunk)
            else:
                sampled_out += 1
        else:
            kept.append(chunk)
    print(f"benchmark corpus: {len(kept)} chunks "
          f"(full corpus {len(full)}; DDInter chunks sampled 1-in-6, {sampled_out} held out)")
    return kept


def main() -> None:
    dataset = Dataset()
    corpus = benchmark_corpus(dataset)
    eval_set = json.loads((ROOT / "evaluation" / "retrieval_eval.json").read_text())
    queries = eval_set["queries"]
    relevant = [set(q["relevant"]) for q in queries]

    results: dict = {"corpus_chunks": len(corpus), "queries": len(queries), "models": {}}
    indexes: dict[str, RetrievalIndex] = {}

    # Hash embedder: offline reference point (not a candidate).
    hash_index = RetrievalIndex(corpus, HashEmbedder())
    results["models"][HashEmbedder.name] = {
        "vector": evaluate_rankings(run_rankings(hash_index, queries, "vector"), relevant),
        "hybrid": evaluate_rankings(run_rankings(hash_index, queries, "hybrid"), relevant),
    }

    best_name, best_metrics = None, None
    for model_name in CANDIDATES:
        try:
            index = RetrievalIndex(corpus, SentenceTransformerEmbedder(model_name))
        except Exception as exc:  # download/load failure — record honestly
            results["models"][model_name] = {"error": f"{type(exc).__name__}: {exc}"[:300]}
            print(f"{model_name}: FAILED {exc}")
            continue
        indexes[model_name] = index
        vec = evaluate_rankings(run_rankings(index, queries, "vector"), relevant)
        hyb = evaluate_rankings(run_rankings(index, queries, "hybrid"), relevant)
        results["models"][model_name] = {"vector": vec, "hybrid": hyb}
        print(f"{model_name}: vector={vec} hybrid={hyb}")
        if best_metrics is None or vec["mrr"] > best_metrics["mrr"]:
            best_name, best_metrics = model_name, vec

    config = {"embedding_model": HashEmbedder.name, "mode": "hybrid", "reranker": False,
              "note": "No real embedding model could be loaded; offline fallback ships."}
    decisions = []
    if best_name is not None:
        vec = results["models"][best_name]["vector"]
        hyb = results["models"][best_name]["hybrid"]
        hybrid_ok = hyb["mrr"] > vec["mrr"] and hyb["hit@1"] >= vec["hit@1"]
        mode = "hybrid" if hybrid_ok else "vector"
        decisions.append(
            f"Hybrid {'ADOPTED' if hybrid_ok else 'REJECTED'} for {best_name}: "
            f"vector MRR {vec['mrr']} vs hybrid MRR {hyb['mrr']}, "
            f"Hit@1 {vec['hit@1']} vs {hyb['hit@1']} (bar: MRR improves, Hit@1 not worse).")
        base = hyb if hybrid_ok else vec
        reranker_ok, rr_metrics = False, None
        try:
            reranker = CrossEncoderReranker()
            rr = evaluate_rankings(
                run_rankings(indexes[best_name], queries, mode, reranker), relevant)
            rr_metrics = rr
            reranker_ok = (rr["hit@1"] > base["hit@1"] and rr["mrr"] > base["mrr"]
                           and rr["hit@5"] >= base["hit@5"])
            decisions.append(
                f"Reranker {'ADOPTED' if reranker_ok else 'REJECTED'}: base Hit@1/MRR/Hit@5 "
                f"{base['hit@1']}/{base['mrr']}/{base['hit@5']} vs reranked "
                f"{rr['hit@1']}/{rr['mrr']}/{rr['hit@5']} (bar: Hit@1 and MRR improve, Hit@5 not worse).")
        except Exception as exc:
            decisions.append(f"Reranker could not be evaluated: {type(exc).__name__}: {exc}")
        results["reranker_on_best"] = rr_metrics
        config = {"embedding_model": best_name, "mode": mode, "reranker": reranker_ok,
                  "vector_metrics": vec, "hybrid_metrics": hyb, "reranker_metrics": rr_metrics,
                  "note": "Measured on this machine by evaluation/benchmark_retrieval.py."}
    results["decisions"] = decisions
    (ROOT / "evaluation" / "retrieval_config.json").write_text(json.dumps(config, indent=1))
    (ROOT / "evaluation" / "benchmark_results.json").write_text(json.dumps(results, indent=1))

    lines = ["# Retrieval benchmark — RxDecode (FR-19/20/21, AC-7)", "",
             f"Benchmark corpus: {len(corpus)} chunks (all catalogue, brand, curated "
             "interaction and flag chunks, plus a deterministic 1-in-6 sample of the "
             "DDInter severity-only chunks — see benchmark_retrieval.py for the "
             "rationale; the shipped index uses the full corpus). Frozen evaluation "
             f"set: {len(queries)} questions (evaluation/retrieval_eval.json). "
             "Measured on this machine; models that failed to download are recorded "
             "with their error.", "",
             "| Model | Mode | Hit@1 | Hit@5 | MRR |", "|---|---|---|---|---|"]
    for name, res in results["models"].items():
        if "error" in res:
            lines.append(f"| {name} | — | DOWNLOAD/LOAD FAILED: {res['error']} | | |")
            continue
        for mode in ("vector", "hybrid"):
            m = res[mode]
            lines.append(f"| {name} | {mode} | {m['hit@1']} | {m['hit@5']} | {m['mrr']} |")
    if results.get("reranker_on_best"):
        m = results["reranker_on_best"]
        lines.append(f"| {config['embedding_model']} + reranker | {config['mode']}+rerank "
                     f"| {m['hit@1']} | {m['hit@5']} | {m['mrr']} |")
    lines += ["", "## Decisions (pre-registered bars)", ""]
    lines += [f"- {d}" for d in decisions] or ["- No real model loaded; fallback ships."]
    lines += ["", f"## Shipped configuration\n\n```json\n{json.dumps(config, indent=1)}\n```", ""]
    (ROOT / "docs" / "retrieval-benchmark.md").write_text("\n".join(lines))
    print("\n".join(decisions))
    print("config:", config)


if __name__ == "__main__":
    main()
