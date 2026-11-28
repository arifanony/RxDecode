# Open-source audit — RxDecode (FR-31)

Date: 2026-11-26. Method: web research (sources in
`~/workspace/research_notes/rxdecode-open-source-audit-20261126-0036/report.md`).
Question: has RxDecode used all the available open source it can?

## Answer

No — not quite. The gap is OCR / photo reading, not embeddings,
retrieval, chat or hosting. RxDecode already uses open source where
it is strongest (e5-small-v2 embeddings, free datasets, Python /
FastAPI + Docker). Hybrid search and a cross-encoder reranker were
measured and rejected on a pre-registered bar, so open-source
availability there does not overturn the decision. The one component
still handed entirely to a closed service is reading medicine
strip/box photos: Gemini 2.5 Flash does that today, with no
open-source OCR in the stack.

## Recommendation table

| Component | What RxDecode uses now | Available open-source options | Decision |
|---|---|---|---|
| OCR — primary, photo of strip/box | Gemini 2.5 Flash (closed) | RapidOCR 3.10.0 (Apache-2.0, PP-OCRv6 via ONNX); PaddleOCR 3.7.0 PP-OCRv6 (Apache-2.0 code + weights); PaddleOCR-VL 0.9B/1.6 (Apache-2.0) | DECISION 2026-11-26 (Arif, overriding the audit's original order): Gemini 2.5 Flash is the PRIMARY OCR, RapidOCR is the fallback. Reason: the OCR must read handwritten prescriptions, and a vision model reads handwriting far better than printed-text OCR engines. Cost is negligible (~$0.0005 per full-HD phone photo, $0 on the free tier). RapidOCR stays as the one open-source fallback for when no Gemini key is connected. |
| OCR — fallback / clean scans | Gemini 2.5 Flash | Tesseract 5.5.3/5.5.4 (Apache-2.0, `apt install tesseract-ocr`, ~10 MB, CPU-only) | ADOPT as a cheap second engine. Useful on clean flat box/label scans; do not use alone on photos. |
| OCR — other engines | — | EasyOCR 1.7.2 (Apache-2.0); docTR 1.1.0 (Apache-2.0); Surya 2.5 (code Apache-2.0, weights modified OpenRAIL-M, free only under $5M funding/revenue); TrOCR (MIT, line recogniser only) | REJECT EasyOCR (stale Sep 2024, worst accuracy in tests). REJECT docTR as primary (accurate but ~6x slower than RapidOCR). DEFER Surya (licence threshold + GPU requirement). REJECT TrOCR as standalone OCR (no detection). |
| OCR — page-level VLM readers | Gemini 2.5 Flash | PaddleOCR-VL-1.6 (Apache-2.0); olmOCR 2 7B (Apache-2.0); MinerU 4.0 (extra terms above 100M MAU / $20M/mo revenue); GOT-OCR2.0 (Apache-2.0); Qwen3-VL (Apache-2.0); SmolVLM2 / Moondream 2B (Apache-2.0) | DEFER all for the free-tier CPU MVP (GPU requirement and/or hallucination risk). PaddleOCR-VL is the first to revisit if a GPU host is ever funded. |
| Embeddings | e5-small-v2 (33M, 384d, MIT) | bge-small-en-v1.5 (MIT, MTEB retrieval 53.86 vs e5-small 48.46); nomic-embed-text-v1.5 (Apache-2.0); Qwen3-Embedding-0.6B (Apache-2.0) | REJECT a swap / DEFER. e5-small-v2 is already open, tiny and CPU-cheap; no evidence a swap changes medicine-name retrieval (exact strings dominate). |
| Hybrid search (BM25 + vector) | Vector-only (hybrid measured and rejected on pre-registered bar) | rank_bm25 (Apache-2.0); Qdrant / Milvus built-in BM25 + RRF (Apache-2.0) | REJECT re-adopting hybrid + rerank. Availability is not the blocker; the project's own measurement rejected it. DEFER a narrow exception: a zero-cost BM25 exact-match fallback for drug names, tested separately against the same bar. |
| Rerankers | None (cross-encoder measured and rejected) | cross-encoder/ms-marco-MiniLM-L6-v2 (Apache-2.0, ~44 ms/query CPU); bge-reranker-base (MIT); bge-reranker-v2-m3 (Apache-2.0, ~9 s CPU — unusable) | REJECT. Same reason as hybrid: measured and rejected. If the bar ever changes, MiniLM-L6-v2 is the only CPU-viable candidate. |
| Chat / LLM (grounded answers) | Gemini 2.5 Flash (closed, free tier) | Qwen3 (Apache-2.0, 0.6B–8B via Ollama); Gemma 4 (Apache-2.0); gpt-oss 20B (Apache-2.0) | DEFER local LLM for the MVP; KEEP Gemini free tier. Qwen3-4B is the realistic minimum and no free-tier CPU host runs it useably alongside embeddings + OCR. Revisit if the Gemini free tier is withdrawn; then Qwen3-4B via Ollama on Oracle is the path. |
| Vector store | In-process (store unspecified) | FAISS (MIT); Chroma (Apache-2.0); Qdrant (Apache-2.0); pgvector; Milvus (Apache-2.0) | ADOPT / KEEP FAISS or Chroma in-process. $0, no server to operate. REJECT Qdrant/Milvus as a separate server for the MVP. |
| Memory layer | Memory-layer-pro (author's own adapter, mock mode in demo) | Mem0 (Apache-2.0); Graphiti/Zep, Letta, Cognee, ReMe (all Apache-2.0) | DEFER replacing the author's adapter; ADOPT Mem0 only if real cross-session memory becomes a requirement. Mock is acceptable for the demo. |
| Hosting / infra | Python/FastAPI + Docker (Oracle dev VM) | Render free ($0, sleeps after 15 min); Oracle Cloud Always Free ($0, 4 OCPU/24 GB ARM, no expiry); Fly.io / Railway ($2–7/mo); Hugging Face Docker Spaces (requires PRO) | ADOPT Render free ($0) for a demo link if needed, with Oracle Always Free ($0) as the always-on target. Paid fallbacks ($5–7/mo) still fit the $50 total cap for 7–10 months. |
| Datasets | DDInter 2.0, openFDA/DailyMed, RxNorm, Jan Aushadhi/NPPA (all free/open) | No additional open dataset found that adds Indian brand/generic mapping beyond these lists. | KEEP — no change. The dataset side is already fully open. |

## OCR evidence (the decision that matters)

Measured on 190 real images (Prometheus benchmark, verified live
2026-11-26). No head-to-head benchmark on Indian medicine strips
exists — every number below is on receipts, documents, screenshots
or generic document benchmarks, not on specular blister foil,
curved strips, tiny pharma type or Hindi/English mixed packs.

| Engine | Words found | Time (190 images) | Notes |
|---|---|---|---|
| PaddleOCR 3.7.0 PP-OCRv6 | 95.1% | 1,528 s total | Best overall on photos. Slowest in this run. |
| RapidOCR 3.10.0 | 92.4% | 137 s total, median 0.3 s/receipt | Same PaddleOCR models via ONNX; ~11x faster for −2.7 pp words. The pragmatic MVP pick. |
| docTR 1.1.0 | 95.0% | 865 s | Ties PaddleOCR on accuracy, ~6x slower than RapidOCR. |
| EasyOCR 1.7.2 | 75.2% | — | Clearly behind; last release Sep 2024. |
| Tesseract 5.5.0 | 67.5% | — | 37.6% on receipt photos (24/80 returned nothing); excellent on clean flat scans. |

Licences: Tesseract, PaddleOCR, RapidOCR, EasyOCR, docTR are all
Apache-2.0 (code and, for PaddleOCR/RapidOCR, weights) — no fee, no
revenue threshold, commercial use permitted. Surya is the exception
(code Apache-2.0, weights modified OpenRAIL-M, free only for
research/personal/startups under $5M funding/revenue).

Docker notes: Tesseract is one `apt-get install tesseract-ocr`
line. RapidOCR is `pip install rapidocr onnxruntime` — no
PaddlePaddle, no PyTorch. PaddleOCR's default CPU install was
broken in Nov 2026 (paddlepaddle 3.3.1, issue #18162) — pin
paddlepaddle 3.2.2 in the Dockerfile and test the image, or use
PaddleOCR's own `engine="onnxruntime"`.

Hindi: PaddleOCR's unified PP-OCRv6 model covers 50 languages;
Hindi/Devanagari is not in that set — `lang="hi"` loads a
PP-OCRv5 Devanagari recogniser instead. Test Hindi packs
explicitly; do not assume the English model reads them.

Indian-packaging evidence: PharmaVision (2026, 9,500-image
250-class Indian packaging set) reports conventional OCR has
"systematic difficulties on specular blister-strip surfaces and
pharmaceutical typefaces"; its fully open-source offline pipeline
(LLaVA-1.5 7B) reached 83.0% overall vs 91.4% for closed Gemini as
an upper bound. That measurement still needs doing on RxDecode's
own photos.

## What this means for the build (M6)

1. Gemini 2.5 Flash is the primary photo-to-text path (DECISION-ecede8e5,
   Arif 2026-11-26 — handwriting accuracy on prescriptions, negligible
   cost). Add RapidOCR as the open-source fallback and Tesseract as a
   second engine (OCR task). Validate both on RxDecode's own
   strip-photo test set (AC-4 set) and on handwritten prescriptions
   before either replaces Gemini vision; the fallback runs when no
   Gemini key is connected or the key is exhausted.
2. Keep e5-small-v2, vector-only retrieval, Gemini free tier for
   chat, and the in-process vector store. Do not re-adopt hybrid or
   a reranker (measured and rejected).
3. Keep Memory-layer-pro as the memory system (live mode in M6);
   Mem0 is the documented fallback if the author's adapter is ever
   replaced.
4. A $0 MVP is achievable on licences: RapidOCR/Tesseract +
   e5-small-v2 + FAISS/Chroma + Gemini free tier + Render free or
   Oracle Always Free. The only hard cost risk is Gemini over
   free-tier limits and any paid host upgrade, both inside the $50
   cap.

## Could not verify

- No benchmark on Indian medicine strips/boxes for any OCR engine.
  Adoption is conditional on RxDecode's own strip-photo eval.
- Gemini 2.5 Flash free-tier limits: sources disagree (250 vs
  ~1,500 requests/day); Google now publishes limits per-project in
  AI Studio. Verify in the project's own AI Studio console.
- PaddleOCR default-install CPU breakage (Nov 2026) may be fixed by
  build time — pin the version and test.
- Oracle Always Free capacity in Mumbai for a new account: reported
  working by one author, "out of host capacity" lottery by others.
