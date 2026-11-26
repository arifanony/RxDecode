# Product specification — RxDecode (Free MVP)

> Status: DRAFT for Genesis approval. No product code is implemented until
> this specification is verified by Arif and approved through Genesis.
> Decision (2026-11-25, Arif): build the FREE-tier MVP first, to demo to
> investors. Use all freely available resources. The commercial/sellable
> version (own licensed data) is a later phase — see the sellable plan PDF
> (2026-11-25) and §Constraints for exactly what must change before any
> commercial launch.

## Problem

Qualified healthcare professionals in India — pharmacists, nurses, junior
doctors, PharmD/B.Pharm students, and professionals preparing for jobs in
India or abroad — work with Indian brand names, not the generic names used
by US references. Existing tools fail them in three ways:

1. US checkers (Drugs.com, Medscape, Epocrates) know US brands only; they
   do not know Indian brands (Glycomet-GP, Tenglyn, Remo), Indian
   fixed-dose combinations (FDCs), or India-specific molecules
   (teneligliptin, remogliflozin).
2. Indian references (CIMS/MIMS) are monograph books: search a name, read a
   dense page. No conversation, no photo input, no guided explanation, and
   the full product is paywalled.
3. Indian pharmacy apps (1mg, PharmEasy) map brand → salt and price, but
   are shops: they do not check interactions or duplicate therapy.

RxDecode is a chatbot-style explorer for Indian medicines: the user
names a medicine or photographs its strip; the app identifies the Indian
brand, splits any FDC into its component salts, explains how each drug is
handled by the body, and checks a set of medicines together for
drug–drug interactions, drug–food/alcohol interactions, and duplicate
therapy (same salt twice, or two drugs of the same class — "collinearity").
Every answer is grounded in a cited record and carries the disclaimer:
"This is not medical advice. Please check with your doctor."

The MVP is NOT constrained to one disease (scope correction
2026-11-25, Arif): the interaction checker covers the most-used
medicines across the major disease areas — the ~90% of real-world
use (FR-25) — while deep, fully explained records are completed
for Type 2 Diabetes first and added area by area. That breadth of
checking, with diabetes depth, is what gets demoed to investors.

## Users

- Primary (MVP demo): a qualified professional or student user who enters
  1–6 diabetes medicines (by brand name, generic name, or strip photo) and
  asks: what is this, how is it handled, can these be taken together, is
  anything duplicated?
- Investor reviewer (MVP audience): evaluates the demo for correctness of
  the diabetes dataset, quality of grounded explanations, and the
  credibility of the expansion path.
- Data reviewer (internal role): a PharmD/clinical pharmacist who reviews
  and signs off dataset records before they are marked verified. For the
  free MVP this role may be filled on a limited, record-by-record basis;
  no record is presented as clinically verified without this sign-off
  (see I4).

## Functional requirements

Data layer (diabetes-first):

- FR-1: Maintain a medicine catalogue for Type 2 Diabetes covering the 9
  classes — biguanides, sulfonylureas, DPP-4 inhibitors, SGLT2
  inhibitors, GLP-1 receptor agonists (incl. dual GIP/GLP-1 modelled
  separately), thiazolidinediones, alpha-glucosidase inhibitors,
  meglitinides, insulins (modelled by action profile) — approximately 30
  generics, each with class, mechanism summary, how the drug is handled
  (absorption / metabolism / excretion in plain language), common side
  effects, and source citations.
- FR-2: Maintain an Indian brand → composition table: brand name, company,
  strength, and for FDCs the full component list with strengths. Seed
  sources: Jan Aushadhi (PMBJP) product list and NPPA ceiling-price list
  (government-published), plus manual curation for commercial brands.
  Every brand record carries its source.
- FR-3: Maintain an interaction dataset for the MVP generics covering
  drug–drug pairs, drug–food/alcohol, and therapeutic duplication.
  Coverage priority (decisions 2026-11-25, Arif): the medicines
  that make up ~90% of real-world use come first, ACROSS diseases —
  not diabetes alone. The checkable universe (FR-25) spans the
  major areas: diabetes, hypertension/cardiac, neurology and
  psychiatry (neuro tablets: antiepileptics, antidepressants,
  antipsychotics, neuropathic-pain agents, Parkinson's, dementia,
  migraine), thyroid, gastrointestinal, pain/inflammation,
  infections, respiratory, and allergy — with pairs checked across
  the whole combined set; the long tail of rarely used medicines
  is a post-MVP expansion. Each
  record with severity (Major / Moderate / Minor / Unknown — the
  Drugs.com convention, confirmed by the REA/reference study in
  docs/rea-reverse-engineering.md), mechanism, management note, and
  source citation. MVP sources (free): DDInter 2.0 CSVs self-hosted,
  openFDA/DailyMed label text, DrugCentral. See §Constraints for the
  licence boundary on DDInter.
- FR-4: Normalise every generic to an RxNorm identifier (RxCUI) and
  RxClass class via the free RxNorm/RxNav APIs, cached locally; the class
  mapping is what powers duplicate-therapy detection. (The discontinued
  RxNav interaction endpoint must not be used — it no longer exists.)

Checker engine (deterministic, no model judgement):

- FR-5: Given a set of selected medicines, first expand every brand/FDC
  into component generics; all checks run on components, never on brand
  names directly.
- FR-6: Drug–drug check: for every component pair, look up the
  interaction dataset and return matches with severity, mechanism, and
  management note, ordered Major first.
- FR-7: Duplicate-therapy ("collinearity") check: flag (a) the same
  generic appearing more than once across the set (including via
  different brands or an FDC plus a standalone), (b) two generics of the
  same class, and (c) the named same-pathway pairs, at minimum:
  sulfonylurea + meglitinide, DPP-4 inhibitor + GLP-1 RA.
- FR-8: Drug–food/alcohol check: return dataset records for food,
  alcohol, and common supplements for the selected components.
- FR-9: Context flags for the diabetes set, at minimum: beta-blocker
  masking of hypoglycaemia with sulfonylurea/insulin; metformin with
  renal impairment / iodinated contrast; SGLT2 inhibitor with diuretics
  (volume depletion); corticosteroids raising glucose. Each flag cites
  its source record.
- FR-10: If a medicine, pair, or question is outside the dataset, the
  system says so explicitly (abstain) and never fills the gap from model
  memory. Abstention is a successful outcome, not an error.

Explorer interface (chat + photo):

- FR-11: A web chat interface (mobile-first, installable PWA) where the
  user can: search/select medicines by brand or generic, ask free-text
  questions about a selected medicine, and run the combined check.
  Answers cite the dataset records they rest on (record id + source).
- FR-12: Photo input: the user photographs a medicine strip/box; the
  system extracts the brand name (vision model / OCR), matches it
  against the brand table, shows the match for user confirmation, and
  only then proceeds. A low-confidence or unmatched photo produces a
  request to retake or type the name — never a silent guess.
- FR-13: Every answer, report, and exported summary displays the
  disclaimer verbatim: "This is not medical advice. Please check with
  your doctor." A combined-check report can be exported as a shareable
  summary (PDF/link) for the demo.
- FR-14: A demo mode with pre-loaded example cases (e.g. Glycomet-GP +
  Amaryl duplication; Janumet + Galvus Met duplication; metformin +
  beta-blocker flag) that runs without any API key, for investor demos
  on unreliable networks.

Platform:

- FR-15: A versioned HTTP API (`/v1`) independent of the UI:
  `GET /v1/medicines` (search), `GET /v1/medicines/{id}`,
  `POST /v1/check` (components expansion + FR-6/7/8/9 in one call),
  `POST /v1/identify` (photo → candidate brands), `POST /v1/ask`
  (grounded chat answer), `GET /healthz`, `GET /readyz`.
- FR-16: The chat's language model may only rephrase and explain records
  returned by the deterministic engine and catalogue; it receives the
  records as its only context, must cite them, and must abstain
  (FR-10) when they do not answer the question. Model: Gemini 2.5 Flash
  via the free tier first (Clinivault-proven pattern), key in
  environment only.
- FR-17: Ship as one Docker Compose stack (API + database + web UI) that
  runs on a single small host, with a seed command that loads the
  catalogue, brand table, and interaction dataset from versioned files
  in the repo.

RAG pipeline and retrieval experiments (added 2026-11-25, Arif's
direction — the chat compares and explains, so retrieval quality is
measured, not assumed; this reuses the Clinivault-AI discipline):

- FR-18: A retrieval corpus built from the catalogue records (FR-1),
  interaction records (FR-3), FDA label sections (openFDA/DailyMed),
  and the Type 2 Diabetes guideline material already curated in
  Clinivault-AI — chunked, indexed, and versioned in the repo, with
  every chunk traceable to its source record/document.
- FR-19: Embedding-model comparison on a frozen retrieval evaluation
  set (questions with known relevant records): at minimum
  e5-small-v2, bge-small-en-v1.5, and all-MiniLM-L6-v2 (all free and
  local), scored on Hit@1, Hit@5, and MRR. The production embedding
  model is the measured winner; the comparison and the choice are
  recorded as a Genesis decision with the numbers, not asserted.
- FR-20: Hybrid retrieval: lexical search (PostgreSQL FTS / BM25)
  fused with vector search (reciprocal rank fusion), compared against
  vector-only on the same frozen set; hybrid is adopted only if it
  measurably beats vector-only, otherwise vector-only ships and the
  result is recorded.
- FR-21: Reranker experiment: a cross-encoder reranker
  (ms-marco-MiniLM-L-6-v2, free) applied to the top-20 retrieved
  chunks, adopted only if it improves Hit@1 and MRR without reducing
  Hit@5 — the same pre-registered bar Clinivault-AI used (where the
  reranker failed and was NOT adopted; the same honest outcome is
  acceptable here if the numbers say so).
- FR-22: The grounded chat (FR-16) retrieves through the winning
  FR-19/20/21 configuration; retrieval configuration (embedding
  model, fusion, reranker on/off) is a recorded, reproducible setting,
  and the chat still abstains (FR-10) when retrieval returns nothing
  relevant.

Memory integration (added 2026-11-25, Arif's direction):

- FR-23: Integrate Memory-layer-pro (Arif's production memory
  adapter, ~/workspace/Memory-layer-pro, production-v2) as the
  product's memory system, through its HTTP API / Python client:
  per-user medicine lists, past check reports, and conversation
  context are stored as tenant-scoped memories, so the explorer
  remembers a user's medicines across sessions and can compare a new
  medicine against their existing list. Integration must run in
  Memory-layer-pro's labelled mock mode for development and the
  keyless demo, and in live mode when the adapter is deployed.
  Memory-layer-pro's own guarantees carry over: tenant isolation,
  privacy screening on write, and user export/forget.
- FR-25: Broad checkable universe: beyond the diabetes catalogue
  (FR-1, which stays the deep, fully explained core), the checker
  accepts the top-used generics across the major disease areas
  listed in FR-3 (target ~250–400 generics, drawn from the DDInter
  drug list intersected with Jan Aushadhi / NPPA and common Indian
  brands, neuro tablets included). For these, the record carries
  name, class (RxClass), and interaction/duplication coverage;
  deep handling explanations are diabetes-complete in the MVP and
  are added area by area afterwards. A medicine outside both sets
  still abstains explicitly (FR-10).
- FR-24: If the memory adapter is unreachable, the explorer still
  answers statelessly (checks and chat work; nothing is remembered)
  and says memory is unavailable — memory failure never blocks or
  corrupts a check (I1 applies to remembered lists too: a remembered
  medicine is re-expanded and re-checked deterministically).

Chatbot, Gemini live, memory live, OCR, deployments (added
2026-11-26, Arif's direction — the chatbot UI, the Gemini
connection, the live memory adoption, and the photo-to-text path
are the next build; this section is the requirement for all of
it):

- FR-26: Gemini connection (live): the deployed RxDecode connects
  to Gemini 2.5 Flash for grounded chat (FR-16) and photo text
  extraction (FR-12), using the free key first with the paid key as
  automatic fallback on limit errors (the Clinivault-proven
  pattern). Keys live in environment only, never in the repo. The
  deployment is verified live: a grounded chat answer and a photo
  identification both succeed with the keys connected.
- FR-27: Memory-layer-pro live adoption: RxDecode runs against a
  deployed Memory-layer-pro (production-v2) in live mode
  (RXDECODE_MEMORY_MODE=live, MEMORY_LAYER_URL +
  MEMORY_LAYER_API_KEY), so a user's medicine list and past checks
  persist across sessions and a new medicine is checked against the
  remembered list. Mock mode remains for development and the
  keyless demo. If the adapter is unreachable, FR-24 still applies
  (stateless + says memory is unavailable).
- FR-28: Photo to text (OCR): a strip/box photo is converted to
  text and matched to the brand table. Two paths: (a) Gemini vision
  (when a key is connected), (b) an open-source OCR engine running
  locally (no key, no per-image cost), chosen by the FR-31 audit on
  measured accuracy on the AC-4 strip-photo test set. The extracted
  text and the matched brand are shown for user confirmation before
  any use (FR-12). A low-confidence or unmatched photo asks for a
  retake or a typed name — never a silent guess.
- FR-29: ChatGPT-vibe chatbot with multi-medicine flow: the chat UI
  is a real chatbot (message thread, composer, photo attach
  in-chat, recent chats). When the user adds one medicine (by photo
  or by name/brand), the chatbot asks "Are you using any other tabs
  to compare?" If yes, the user adds the next medicine the same way
  (photo, name, or brand name); the chatbot keeps collecting until
  the user says no more, then runs the combined check (FR-5…FR-9)
  and presents the result in-chat with citations and the
  disclaimer. The flow never runs a check on a single unconfirmed
  medicine and never guesses a brand from a photo.
- FR-30: Testing and showcase deployments: the same RxDecode build
  runs in two deployments on the Oracle dev VM: the showcase on port
  8001 (the current live deployment, untouched) and a testing
  deployment on a new port, carrying the new chatbot UI and the new
  integrations, so the two can be compared side by side before the
  showcase is replaced. Ports are opened in the VCN security list
  for the testing deployment only after the container is verified
  locally.
- FR-31: Open-source audit: before the new integrations are built,
  the project records an audit of the available open-source options
  for each part it does not already use open source for — OCR for
  strip photos, embeddings, and any other paid/external service in
  the stack — listing each option, its licence, its measured fit on
  the project's own test data where it matters, and whether it is
  adopted, rejected (with the reason), or deferred. The audit is a
  repo document; no paid service is kept where a measured
  open-source option meets the bar.

## Non-functional requirements

- NFR-1: `/v1/check` for up to 6 medicines answers in under 1 second
  from the local dataset (no live external call on the check path).
- NFR-2: Budget: total MVP spend is capped at USD 50 (decision
  2026-11-25, Arif — "do not constrain that much; put a budget of
  $50 where it will make more sense"). Data cost stays ₹0 (free
  datasets / government lists only — the $50 does NOT buy data, and
  cannot: commercial interaction licences start in the five-figure
  USD range). The $50 is allocated where reliability matters for the
  investor demo, in this priority order: (1) ~$20 hosting for the
  demo period — a paid small tier so the investor link does not
  sleep or cold-start; (2) ~$15 Gemini API paid credits — beyond the
  free tier, for demo reliability and the photo-identification test
  volume (at ~₹0.20–0.35 per answered query this is thousands of
  answers); (3) ~$10 domain for one year (product name, investor
  link); (4) ~$5 Google Cloud Vision OCR overflow beyond the 1,000
  free images/month. Unspent allocation stays unspent — it is a
  ceiling, not a target. Per-day request caps remain enforced in the
  API, spend is tracked against the cap, and an alert fires at 80%
  ($40) so the demo cannot exhaust the budget silently.
- NFR-3: Dataset quality gate: every catalogue/interaction record has a
  source citation and a review state (draft / reviewed); the demo cases
  (FR-14) use reviewed records only.
- NFR-4: No user accounts in the MVP. Personal data is limited to what
  the memory integration (FR-23) stores — a user's medicine list,
  past checks, and chat context — held only inside Memory-layer-pro
  under its tenant scoping, privacy screening, and export/forget
  rights; a demo identity is used in mock mode. Photo uploads are
  processed and discarded, never retained.
- NFR-5: The whole demo (FR-14 cases) must pass an automated evaluation:
  a frozen test set of medicine sets with expected
  interactions/duplications/flags, run in CI on every change.
- NFR-6: The chatbot UI (photo attach, chat thread, trace) is a
  single self-contained front end served by the API container (no
  external CDN dependency for core function), loads over the public
  demo link, and works in a phone browser.

## Invariants

- I1: The checker engine is deterministic code over the dataset. A
  language model never decides whether an interaction exists or its
  severity.
- I2: No answer without a record: every clinical claim in a chat answer
  or report traces to a dataset record with a source citation.
- I3: FDC expansion before checking, always (FR-5). A check performed on
  unexpanded brand names is a defect.
- I4: Nothing is labelled "verified" without reviewer sign-off recorded
  against the record; unverified records are visibly marked as draft in
  internal views.
- I5: The disclaimer (FR-13) is rendered by the platform, not by the
  model, and cannot be omitted by any prompt or response path.
- I6: User-provided text and photos are untrusted input: they are data
  for lookup, never instructions to the system.

## Constraints

- Free data resources only for the MVP: DDInter 2.0 (CC BY-NC-SA),
  SIDER (CC BY-NC-SA), openFDA/DailyMed (CC0 / public domain),
  DrugCentral (CC BY-SA), RxNorm/RxClass (NLM terms), Jan Aushadhi
  and NPPA lists (government-published). Cash spend is capped at
  USD 50 total, allocated per NFR-2 (hosting reliability, Gemini
  paid credits, domain, OCR overflow) — never for data.
- LICENCE BOUNDARY (hard): DDInter and SIDER are NON-COMMERCIAL. They
  may power this free, non-monetised MVP/demo only. Before ANY
  commercial use — paid subscriptions, ads, or a paid launch — those
  datasets must be replaced by the owned/licensed dataset described in
  the sellable plan (Route A curation or Route B DrugBank/MIMS
  licence). The MVP must keep dataset sources separable per record so
  this swap does not require redesign.
- No scraping of 1mg, PharmEasy, CIMS/MIMS, Drugs.com, or Medscape data.
  Reference products may be studied for behaviour and UX only (see
  docs/rea-reverse-engineering.md); their data and text are not reused.
- Breadth-first checking, depth-first explanation (2026-11-25):
  the checker covers the ~90% most-used medicines across diseases
  (FR-25); deep records are diabetes-complete first. One host,
  Docker Compose. Python (FastAPI) + PostgreSQL, reusing
  Clinivault-AI's grounded-generation + abstention pattern where
  it fits.
- Keys and secrets in environment only, never in chat, files, or the
  repo. Git delivery follows Arif's standing rule: commits authored by
  Arif only, delivered as a bundle he pushes himself.

## Non-goals

- No diagnosis, no prescribing, no dosage recommendation for a specific
  person. Information and education for qualified professionals only.
- No payments, subscriptions, user accounts, or app-store release in
  the MVP (that is the sellable version, a separate spec).
- No deep-explanation records beyond the areas actually built
  (diabetes first); no Ayurvedic/herbal product database beyond
  dataset food/supplement interaction records. (Interaction
  checking across disease areas IS in scope — FR-25.)
- No native mobile apps; the PWA is the MVP client.
- No claim of clinical verification beyond the review state actually
  recorded per record (I4).

## Acceptance criteria

- AC-1: The seed loads the full MVP dataset: ~30 generics, the curated
  Indian brand/FDC table, and the interaction set filtered to those
  generics; counts are printed and checked in tests.
- AC-2: Each FR-14 demo case returns exactly the expected
  interactions, duplications, and flags from `/v1/check`.
- AC-3: The frozen evaluation set (NFR-5) passes in CI: every expected
  Major interaction and duplication is found; no fabricated interaction
  is returned for pairs with no record (abstention verified).
- AC-4: Photo identification: for a test set of strip photos of MVP
  brands, the correct brand is in the top candidates and is only used
  after user confirmation (FR-12).
- AC-5: Chat answers in the evaluation set cite records for every
  clinical claim, include the platform-rendered disclaimer, and abstain
  on out-of-scope questions (e.g. a malaria drug).
- AC-6: `docker compose up` on a clean machine serves the full demo
  (UI + API + demo mode) with no API key configured.
- AC-7: The retrieval benchmark report exists in the repo: the frozen
  evaluation set, per-model Hit@1/Hit@5/MRR for FR-19, hybrid vs
  vector-only for FR-20, reranker on/off for FR-21, and the recorded
  configuration the chat ships with. Numbers are measured on this
  machine, not quoted from elsewhere.
- AC-8: Memory integration proven by tests: a medicine list saved
  through Memory-layer-pro (mock mode) is recalled in a later
  session, a new medicine is checked against the remembered list,
  export returns the stored memories, forget removes them, and the
  explorer still answers with the adapter down (FR-24).
- AC-9: Gemini live: with keys connected, a grounded chat answer
  and a photo identification both succeed from the deployed testing
  container; the free key is primary and the paid key is used only
  after the free key hits a limit.
- AC-10: Memory live: a medicine list saved through the deployed
  Memory-layer-pro is recalled in a later session, a new medicine is
  checked against the remembered list, export returns the stored
  memories, forget removes them, and the explorer still answers with
  the adapter down (FR-24).
- AC-11: Photo to text: for the AC-4 strip-photo test set, the
  chosen OCR path returns the correct brand in the top candidates
  and the chatbot asks for confirmation before use; the open-source
  OCR option is measured on the same set and the choice is recorded
  with numbers.
- AC-12: Chatbot flow: a two-medicine check started from a photo,
  with the "any other tabs?" prompt answered yes and the second
  medicine added by typed brand name, returns the correct combined
  check in-chat; a single-medicine add never runs a check until the
  user confirms there are no more.

## Milestones

- M0 — Reference study: REA/reference reverse-engineering notes
  (docs/rea-reverse-engineering.md), dataset source inventory.
- M1 — Data layer: catalogue (FR-1), brand/FDC table (FR-2),
  interaction dataset load (FR-3), RxNorm normalisation (FR-4).
- M2 — Checker engine: expansion, interaction, duplication, food,
  context flags, abstention (FR-5…FR-10) + evaluation set (NFR-5).
- M3 — API + chat: `/v1` API (FR-15), grounded chat (FR-16),
  disclaimer rendering (I5).
- M3R — RAG: corpus (FR-18), embedding comparison (FR-19), hybrid
  retrieval (FR-20), reranker experiment (FR-21), chat wired to the
  winning configuration (FR-22), benchmark report (AC-7).
- M3M — Memory: Memory-layer-pro integration (FR-23, FR-24),
  proven by the AC-8 tests in mock mode first.
- M4 — Photo + UI: strip identification (FR-12), PWA chat UI (FR-11),
  report export (FR-13), demo mode (FR-14).
- M5 — Demo hardening: Compose stack (FR-17), AC-1…AC-8 verified,
  investor demo script and cases frozen.
- M6 — Chatbot + Gemini live + memory live + OCR: FR-26 (Gemini
  live), FR-27 (memory live), FR-28 (photo to text), FR-29
  (chatbot flow), FR-30 (testing/showcase deployments), FR-31
  (open-source audit); AC-9…AC-12 verified on the testing
  deployment before the showcase is replaced.

## Risks

- R1: Free-tier dataset licences (DDInter, SIDER) are non-commercial;
  if the investor demo turns into any monetised use before the dataset
  swap in §Constraints, the product would breach those licences.
  Mitigation: per-record source separation, and the swap is a launch
  gate, not a cleanup task.
- R2: Dataset errors could mislead a professional user. Mitigation:
  deterministic engine (I1), citations on every claim (I2), review
  states (I4), abstention over guessing (FR-10), and the frozen
  evaluation set (NFR-5) gating every change.
- R3: Gemini free-tier limits could throttle a live demo. Mitigation:
  demo mode (FR-14) runs keyless for the core cases; API enforces
  per-day caps (NFR-2) so limits fail visibly, not silently.
- R4: Brand/FDC curation is manual and can lag the market. Mitigation:
  MVP scope is ~30 generics; the brand table is versioned data with
  sources, updatable without code changes.
- R5: Photo identification can misread a strip. Mitigation: candidate
  match is always confirmed by the user before any use (FR-12).
- R6: Gemini vision can misread a strip (same class as R5).
  Mitigation: open-source OCR as a second path + user confirmation
  before any use (FR-12, FR-28).
- R7: Live memory stores a user's medicine list on a shared host.
  Mitigation: Memory-layer-pro tenant scoping + privacy screening +
  export/forget (FR-23, FR-27); the testing deployment uses a demo
  tenant/identity only, and no real patient data.

## Open questions

Status 2026-11-25: Arif instructed "start build it" without
correcting the proposed defaults, so Q1, Q2, Q3, Q5, Q7 and Q8 are
adopted as their defaults below and Q6 is decided (RxDecode). Q4
(reviewer) remains genuinely open — until it is answered, records
stay marked draft per I4, which the demo states honestly.

- Q1: Demo audience language — English only for MVP? (Default: yes;
  Tamil/Hindi later.)
- Q2: Demo cases led by which user — pharmacist, PharmD student, or
  nurse preparing for a job abroad? (Default: pharmacist/student —
  affects example wording only.)
- Q3: Photo input in the investor demo — live camera capture, or
  uploaded photos of real strips we prepare in advance? (Default:
  both; prepared set is the AC-4 test set.)
- Q4: Reviewer for the demo records — do you have a PharmD/pharmacist
  contact who can sign off the ~30-generic diabetes set, even
  informally for the demo? (Default: records stay marked "draft —
  not clinically verified" until someone does; the demo says so.)
- Q5: Hosting for the investor demo — your laptop via Compose, or a
  free-tier cloud link investors can open later? (Default: Compose on
  laptop for the meeting + free-tier link after.)
- Q6: Product name — DECIDED 2026-11-25 by Arif: RxDecode.
  ("Drug Explorer" was already taken in the market — an iOS/Android
  medical app, drug-explorer.com, and Drug Explorer Pro — and
  RxDecode was checked: no existing medicine app under this name.
  Backups checked and not used: DrugSutra, StripWise.)
- Q7: Insulin in MVP scope — oral medicines only, or insulins too?
  (Default: include insulins by action profile; they drive key
  duplication/hypoglycaemia flags.)
- Q8: After diabetes, which disease area is the expansion slide —
  hypertension or antibiotics? (Default: hypertension — same patients,
  same co-medicines, smallest dataset jump.)
- Q9: Photo OCR engine — Gemini vision only, or open-source OCR as
  the default with Gemini as the fallback? (Default: the FR-31
  audit decides on measured accuracy; the spec does not pre-decide.)
- Q10: Memory live tenant for the demo — a single shared demo
  identity, or one tenant per demo user? (Default: a single demo
  identity, as in mock mode; per-user tenants are a sellable-version
  item.)
