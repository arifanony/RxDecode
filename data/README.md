# RxDecode datasets — manifest and coverage definition

**MVP coverage rule (owner direction, 2026-11-25, SPEC FR-25):**
approximately 90% of the most-used medicines **across diseases** are
checkable in the MVP — diabetes, hypertension/cardiac, neurology &
psychiatry (neuro tablets included), thyroid, gastrointestinal,
pain/inflammation, infections, respiratory and allergy. Deep
explanations (handling, side effects) are **diabetes-first**
(`catalogue.json`, depth = "full"); universe records are lighter
(name, class, interaction/duplication coverage, depth = "checkable")
and are deepened area by area post-MVP. The long tail of rarely used
medicines is post-MVP; a medicine outside the universe still abstains
explicitly (FR-10).

| File | Contents | Source / licence |
|---|---|---|
| `catalogue.json` | 30 T2D generics, 9 classes + insulin profiles, handling (absorption/metabolism/excretion), side effects — depth "full" | Curated from openFDA/DailyMed labels (public domain) by `build_catalogue.py`; RxCUIs resolved live from RxNav |
| `context_drugs.json` | 52 top co-medications of a T2D patient (subsumed by the universe) | Curated co-medication list, 2026-11-25 |
| `universe.json` | 304 additional checkable generics across the areas above (386 combined checkable universe) | Built by `build_universe.py`: curated top-use list + class table intersected with the DDInter 2.0 drug index; 264/304 present in DDInter, the rest carry duplication-only coverage and are flagged `in_ddinter: false` |
| `brands.json` | Indian brand → composition table incl. FDC decomposition (130 brands) | Jan Aushadhi / NPPA-published products + manufacturer product information, curated |
| `interactions.json` | 16,644 records: DDInter pairs filtered to the combined universe (16,606) + curated label records (38: priority pairs, food/alcohol, context flags) | Built by `build_interactions.py` from DDInter 2.0 bulk CSVs (CC BY-NC-SA — **non-commercial MVP/demo use only**, SPEC licence boundary) + openFDA/DailyMed curation |
| `interactions_seed.json` | The curated subset (mechanism/management from labels) | openFDA/DailyMed (public domain) |
| `rxnorm_cache.json` | RxNav name → RxCUI cache | RxNorm/RxNav (NLM terms) |
| `raw/ddinter/` | Downloaded DDInter CSVs (git-ignored, re-downloadable) | ddinter2.scbdd.com |

Known gap (recorded honestly): the DDInter **bulk download** holds
222,383 rows — fewer than the ~302k interactions DDInter advertises —
and some well-known pairs (tramadol+sertraline, valproate+lamotrigine,
warfarin+aspirin) are absent from it. Those priority pairs are covered
by curated records sourced from FDA/DailyMed labels instead; nothing
was copied from DDInter's web UI and no DDInter row was invented.

Every record carries `source` and `review_state`. All records are
`draft` — no record is clinically verified until a PharmD reviewer
signs off (SPEC I4, Q4 open). DDInter bulk records carry the published
severity level only; the bulk download contains no mechanism text, and
the records say so.
