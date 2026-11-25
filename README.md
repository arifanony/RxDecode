# RxDecode — Indian medicine explorer (free MVP)

Chatbot-style explorer for qualified health professionals: name a
medicine or photograph its strip → the app identifies the Indian brand,
splits any fixed-dose combination into its component salts, explains how
each drug is handled by the body, and checks a set of medicines together
for drug–drug interactions, drug–food/alcohol interactions, and duplicate
therapy ("collinearity"). Every answer cites its records and carries the
disclaimer: **"This is not medical advice. Please check with your doctor."**

Built with Genesis (spec + plan in `.genesis/`, SPEC.md is the master
copy). All commits are authored by Arif; delivery is a git bundle he
pushes himself. Nothing is pushed from here.

## Coverage

- **Deep records:** 30 Type 2 Diabetes generics (9 classes + insulin
  profiles) with handling explanations — `data/catalogue.json`.
- **Checkable universe (FR-25):** 386 top-used generics across
  diabetes, hypertension/cardiac, neurology & psychiatry, thyroid, GI,
  pain/inflammation, infections, respiratory and allergy —
  `data/universe.json` + `data/context_drugs.json`. Records are light
  (name/class/interactions); depth is marked `full` vs `checkable`.
- **Brands:** 130 Indian brands with FDC decomposition.
- **Interactions:** 16,644 records — real DDInter 2.0 pairs (16,606)
  plus 38 curated label records. DDInter/SIDER are non-commercial:
  free MVP/demo only; they must be swapped before any monetisation.
- All records are `draft` — no PharmD sign-off yet (SPEC Q4).

## Run it (keyless demo)

```bash
docker compose up          # serves UI on :8000, no API key needed
# or, without Docker:
PYTHONPATH=src python -m uvicorn rxdecode.api:app --port 8000
```

Demo script: `docs/demo-script.md`. Retrieval benchmark:
`docs/retrieval-benchmark.md` (e5-small-v2 vector-only ships;
Hit@1 0.923, MRR 0.949; hybrid and reranker rejected on
pre-registered bars). Dataset manifest: `data/README.md`.

## Tests

```bash
pip install -e ".[test]"      # fastapi, uvicorn, pydantic, httpx, pytest, redis
python -m pytest tests/ -q    # 45 tests, incl. the frozen 26-case eval set
python scripts/seed.py         # prints the seed counts (AC-1)
```

## Key endpoints

- `GET /v1/medicines`, `GET /v1/medicines/{id}`
- `POST /v1/check` — FDC expansion + interactions + duplication + food + context flags (max 6 medicines)
- `POST /v1/identify` — strip photo / OCR text → candidates for user confirmation
- `POST /v1/ask` — grounded chat, cites records or abstains
- `GET /v1/demo` — the three scripted investor cases, keyless
- `POST /v1/memory/*` — Memory-layer-pro integration (mock mode by default; live via `MEMORY_LAYER_URL`)

Budget: $50 total cap (NFR-2), enforced as a per-day request cap in the
API; $0 spent in this build.
