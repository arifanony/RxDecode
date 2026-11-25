# RxDecode — investor demo script (keyless, FR-14)

Run: `docker compose up` (or `uvicorn rxdecode.api:app --port 8000`),
open http://localhost:8000. No API key needed. Every screen carries the
disclaimer: "This is not medical advice. Please check with your doctor."

## 1. The problem (30 seconds)

US checkers don't know Indian brands or FDCs; Indian references are
paywalled monographs. RxDecode knows the brand, splits the FDC, explains
handling, and checks the combination.

## 2. Demo case 1 — FDC + standalone duplication (1 minute)

Search and select **Glycomet-GP 1**, then **Amaryl 2mg**, run the check.
Show: the engine expands Glycomet-GP into glimepiride + metformin first,
then flags **glimepiride twice** (same salt under two brands).

## 3. Demo case 2 — two DPP-4 FDCs (1 minute)

Select **Janumet 50/1000** and **Galvus Met 50/1000**. Show: **same-class
duplication** (sitagliptin + vildagliptin, both DPP-4 inhibitors) and
**metformin twice**.

## 4. Demo case 3 — beta-blocker masking (1 minute)

Select **Glycomet-GP 1** and **Betaloc 50**. Show the Moderate flag:
beta-blockers mask the warning signs of sulfonylurea hypoglycaemia.

## 5. Grounded chat (1 minute)

Ask: "How is metformin cleared from the body?" — answer cites the
metformin record. Then ask about a malaria medicine — the system
abstains explicitly instead of guessing.

## 6. Photo (1 minute)

Paste the OCR text from a prepared strip ("Tenglyn 20 Teneligliptin
Zydus") — the correct brand appears as a candidate and is only used
after you confirm it. With a Gemini key, a photo works the same way.

## 7. Memory (1 minute)

Save the list as the demo user, recall it, then check a new medicine
against the remembered list (Glycomet-GP 1 remembered + Amaryl 2mg new
→ glimepiride duplication). Export and forget work from the same panel.

## 8. The numbers (30 seconds)

- Checkable universe: **386 generics** across diabetes, cardiac, neuro
  & psychiatry, thyroid, GI, pain, infections, respiratory, allergy;
  deep explanations diabetes-complete first.
- Interaction records: **16,644** (real DDInter 2.0 pairs + curated
  label records). DDInter and SIDER are non-commercial: demo only,
  swapped before any monetisation.
- Retrieval: measured on this machine — see
  `docs/retrieval-benchmark.md` for the embedding comparison, hybrid
  and reranker decisions with numbers.
- Budget: **$50 total cap** (hosting $20, Gemini credits $15, domain
  $10, OCR overflow $5); $0 spent so far in this build.

## Honest limits (say these out loud)

- Every record is **draft — not clinically verified** (no PharmD
  reviewer yet, SPEC Q4).
- DDInter's bulk download is a subset of its web database; priority
  gaps are covered by label records, flagged in the data manifest.
- Some India-market drugs (cilnidipine, aceclofenac, domperidone…)
  have duplication-only coverage — flagged `in_ddinter: false`.
