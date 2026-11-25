# Retrieval benchmark — RxDecode (FR-19/20/21, AC-7)

Corpus: 684 chunks built from the versioned dataset records (catalogue, brands, interactions). Frozen evaluation set: 26 questions (evaluation/retrieval_eval.json). Measured on this machine; models that failed to download are recorded with their error.

| Model | Mode | Hit@1 | Hit@5 | MRR |
|---|---|---|---|---|
| hash-embedder (offline fallback, not a benchmark candidate) | vector | 0.3077 | 0.6154 | 0.4324 |
| hash-embedder (offline fallback, not a benchmark candidate) | hybrid | 0.6154 | 0.8077 | 0.6999 |
| intfloat/e5-small-v2 | — | DOWNLOAD/LOAD FAILED: InvalidURL: Invalid port: ':1]' | | |
| BAAI/bge-small-en-v1.5 | — | DOWNLOAD/LOAD FAILED: InvalidURL: Invalid port: ':1]' | | |
| sentence-transformers/all-MiniLM-L6-v2 | — | DOWNLOAD/LOAD FAILED: InvalidURL: Invalid port: ':1]' | | |

## Decisions (pre-registered bars)

- No real model loaded; fallback ships.

## Shipped configuration

```json
{
 "embedding_model": "hash-embedder (offline fallback, not a benchmark candidate)",
 "mode": "hybrid",
 "reranker": false,
 "note": "No real embedding model could be loaded; offline fallback ships."
}
```
