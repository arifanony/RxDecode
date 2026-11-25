# RxDecode datasets — manifest and coverage definition

**MVP coverage definition (owner direction, 2026-11-25):** the MVP set =
the Type 2 Diabetes generics in `catalogue.json` **plus the top
co-medications in `context_drugs.json`** — together these make up
approximately 90% of a typical T2D patient's real-world medicine list
(antihypertensives, statins, antiplatelets, PPIs, thyroid hormone,
common analgesics/antibiotics, neuropathy medicines, supplements).
Interaction coverage is filtered across the **combined** set, so
`/v1/check` covers pairs where either side is a commonly used medicine,
not only diabetes–diabetes pairs. Long-tail expansion beyond this set
is post-MVP.

| File | Contents | Source / licence |
|---|---|---|
| `catalogue.json` | 30 T2D generics, 9 classes + insulin profiles, handling (absorption/metabolism/excretion), side effects | Curated from openFDA/DailyMed labels (public domain) by `build_catalogue.py`; RxCUIs resolved live from RxNav |
| `brands.json` | Indian brand → composition table incl. FDC decomposition (89 brands) | Jan Aushadhi / NPPA-published products + manufacturer product information, curated |
| `context_drugs.json` | 52 top co-medications (id, name, class) | Curated co-medication list, 2026-11-25 |
| `interactions.json` | 1,425 records: DDInter pairs filtered to the combined set + curated label records (priority pairs, food/alcohol, context flags) | Built by `build_interactions.py` from DDInter 2.0 bulk CSVs (CC BY-NC-SA — **non-commercial MVP/demo use only**, SPEC licence boundary) + openFDA/DailyMed curation |
| `interactions_seed.json` | The curated subset (mechanism/management from labels) | openFDA/DailyMed (public domain) |
| `rxnorm_cache.json` | RxNav name → RxCUI cache | RxNorm/RxNav (NLM terms) |
| `raw/ddinter/` | Downloaded DDInter CSVs (git-ignored, re-downloadable) | ddinter2.scbdd.com |

Every record carries `source` and `review_state`. All records are
`draft` — no record is clinically verified until a PharmD reviewer
signs off (SPEC I4, Q4 open). DDInter bulk records carry the published
severity level only; the bulk download contains no mechanism text, and
the records say so.
