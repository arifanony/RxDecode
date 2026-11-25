# Reference-product study — REA + product-level reverse engineering

Date: 2026-11-25. Purpose: learn how existing products behave so Drug
Explorer's MVP matches proven conventions — without copying any product's
data or text (all reference interaction databases are licensed).

## REA tooling state (verified on Marley's machine)

- REA = Reverse Engineer Anything (github.com/morluto/rea), MIT, npm
  package `rea-agents`, CLI version 6.10.1.
- `rea doctor`: Node 24.22.1 healthy, host healthy. Native engines
  (Ghidra / IDA / Hopper / JADX) are NOT installed — they are only
  needed for native binaries / APKs, not for JavaScript/web analysis.
- Smoke test passed: `rea analyze-javascript-application` on a sample JS
  app returned a full JavaScript Application Graph with an evidence id
  (ev_083d9090…), module/export inventory, exact confidence — i.e. the
  evidence-backed JS analysis pipeline works end to end here.
- Limitation found: REA's web-bundle analysis needs a local Chrome
  DevTools (CDP) endpoint, and direct fetches of reference sites from
  this VM timed out. So for web products the study below is
  product-level (pages/flows read directly); REA bundle analysis can be
  run later, during M0/M1, on bundles captured through the browser.

## What each reference product taught us

### Drugs.com Interaction Checker (read directly, 2026-11-25)
- Three interaction types in one report: drug–drug, drug–food/beverage
  (incl. alcohol), drug–disease.
- Severity scale: Major / Moderate / Minor / Unknown — adopted as our
  FR-3 severity convention.
- A result explains: what the interaction is, how it occurs, its level
  of importance, and how to handle it — adopted as the shape of our
  interaction records (severity, mechanism, management note).
- Therapeutic duplication is a separate, named warning class — our
  FR-7 duplicate-therapy check.
- Prominent "consult your healthcare provider" framing — our FR-13
  disclaimer follows the same pattern, platform-rendered.
- Data is licensed (Micromedex/Multum/ASHP): behaviour studied, data
  NOT reused.

### Medscape / Epocrates / Lexidrug
- Clinician severity language (Contraindicated / Serious — Use
  Alternative / Monitor Closely / Minor) and multi-drug lists (up to
  ~30 items). Our MVP caps the check set at 6 medicines (NFR-1) and
  keeps the consumer-clear Major/Moderate/Minor scale.
- Lexidrug/Epocrates are paid pro references ($29.99/mo, $179.99/yr):
  evidence the professional segment pays — relevant to the later
  sellable version, not the free MVP.

### CIMS India / MIMS (eMIMSplus)
- The Indian benchmark: 100,000+ India-approved products, brand →
  composition from local prescribing information, interaction checker.
- Monograph UX (search → dense page), subscription-gated. Our
  differentiators: conversation, photo input, FDC-first checking,
  diabetes-depth instead of all-India breadth for the MVP.

### Tata 1mg / PharmEasy
- Best Indian pattern for brand → salt/composition → substitutes.
  Adopted for our brand table presentation (FR-2). Their catalogues
  are proprietary and scrape-prohibited; our brand data comes from
  Jan Aushadhi/NPPA lists + manual curation.

## Conclusion for the build

Reverse engineering gives us conventions, report shape, and UX
patterns — everything except the data. The data is built from free,
legal sources (SPEC §Constraints). No reference product combines
Indian FDC splitting + interaction/duplication checking + photo +
grounded chat, which is the MVP's position.
