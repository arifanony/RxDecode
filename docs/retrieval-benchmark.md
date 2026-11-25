# Retrieval benchmark — RxDecode (FR-19/20/21, AC-7)

Benchmark corpus: 3321 chunks (all catalogue, brand, curated interaction and flag chunks, plus a deterministic 1-in-6 sample of the DDInter severity-only chunks — see benchmark_retrieval.py for the rationale; the shipped index uses the full corpus). Frozen evaluation set: 26 questions (evaluation/retrieval_eval.json). Measured on this machine; models that failed to download are recorded with their error.

| Model | Mode | Hit@1 | Hit@5 | MRR |
|---|---|---|---|---|
| hash-embedder (offline fallback, not a benchmark candidate) | vector | 0.2692 | 0.3846 | 0.3358 |
| hash-embedder (offline fallback, not a benchmark candidate) | hybrid | 0.5769 | 0.7692 | 0.6781 |
| intfloat/e5-small-v2 | vector | 0.9231 | 1.0 | 0.9487 |
| intfloat/e5-small-v2 | hybrid | 0.8462 | 1.0 | 0.9135 |
| BAAI/bge-small-en-v1.5 | — | DOWNLOAD/LOAD FAILED: OSError: BAAI/bge-small-en-v1.5 does not appear to have a file named pytorch_model.bin or model.safetensors. | | |
| sentence-transformers/all-MiniLM-L6-v2 | — | DOWNLOAD/LOAD FAILED: OSError: We couldn't connect to 'https://huggingface.co' to load the files, and couldn't find them in the cached files.
Check your internet connection or see how to run the library in offline mode at 'https://huggingface.co/docs/transformers/installation#offline-mode'. | | |
| intfloat/e5-small-v2 + reranker | vector+rerank | 0.9231 | 1.0 | 0.9615 |

## Decisions (pre-registered bars)

- Hybrid REJECTED for intfloat/e5-small-v2: vector MRR 0.9487 vs hybrid MRR 0.9135, Hit@1 0.9231 vs 0.8462 (bar: MRR improves, Hit@1 not worse).
- Reranker REJECTED: base Hit@1/MRR/Hit@5 0.9231/0.9487/1.0 vs reranked 0.9231/0.9615/1.0 (bar: Hit@1 and MRR improve, Hit@5 not worse).

## Shipped configuration

```json
{
 "embedding_model": "intfloat/e5-small-v2",
 "mode": "vector",
 "reranker": false,
 "vector_metrics": {
  "hit@1": 0.9231,
  "hit@5": 1.0,
  "mrr": 0.9487,
  "queries": 26
 },
 "hybrid_metrics": {
  "hit@1": 0.8462,
  "hit@5": 1.0,
  "mrr": 0.9135,
  "queries": 26
 },
 "reranker_metrics": {
  "hit@1": 0.9231,
  "hit@5": 1.0,
  "mrr": 0.9615,
  "queries": 26
 },
 "note": "Measured on this machine by evaluation/benchmark_retrieval.py."
}
```
