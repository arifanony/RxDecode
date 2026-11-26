"""Photo identification (FR-12) — pluggable, confirmation-first.

Paths:
  - OCR text supplied (keyless): the text is matched against the brand
    table; candidates are returned for user confirmation.
  - Image bytes + Gemini key: Gemini vision extracts the printed brand
    name, which is then matched the same way.
  - Image bytes without a key: returns "needs OCR text or typed name" —
    never a silent guess (FR-12).
A candidate is only ever a candidate: /v1/check runs only after the
user confirms a selection (enforced by the API shape — identify and
check are separate calls).
"""
from __future__ import annotations

import base64
import os
import re

from .data import Dataset


def candidates_from_text(dataset: Dataset, text: str, limit: int = 5) -> list[dict]:
    """Match OCR/typed text against brands and generics."""
    found: dict[str, dict] = {}
    for span in re.findall(r"[A-Za-z][A-Za-z0-9\-\. ]{1,40}", text or ""):
        hit = dataset.resolve(span.strip())
        if hit is not None:
            rec = hit["record"]
            found[rec["id"]] = {
                "kind": hit["kind"], "id": rec["id"],
                "name": rec.get("brand") or rec.get("name"),
                "matched_text": span.strip(),
                "needs_confirmation": True,
            }
    # Also direct substring scan for brand names inside longer OCR text.
    lowered = (text or "").lower()
    for b in dataset.brands.values():
        if b["brand"].lower() in lowered:
            found[b["id"]] = {"kind": "brand", "id": b["id"], "name": b["brand"],
                              "matched_text": b["brand"], "needs_confirmation": True}
    # Most specific (longest) match first — "Glycomet-GP 1" beats "Glycomet".
    return sorted(found.values(),
                  key=lambda c: -len(c["matched_text"]))[:limit]


def _gemini_extract_text(image_bytes: bytes, media_type: str) -> str | None:
    """Vision OCR via Gemini. Returns None only when no key is configured;
    raises RuntimeError with Google's message when the call itself fails,
    so a billing/rate failure is never misreported as 'no key' (FR-26:
    the free key is tried first; on a limit error the paid fallback key
    is tried)."""
    from .gemini import is_retryable_status, key_chain

    keys = key_chain()
    if not keys:
        return None
    # The connector's credential surrogate is only honoured in the
    # x-goog-api-key header (registered placement); a ?key= query param
    # is rejected. Also strip bracketed IPv6 entries from NO_PROXY,
    # which httpx chokes on in this sandbox (Clinivault lesson).
    for var in ("NO_PROXY", "no_proxy"):
        v = os.environ.get(var, "")
        os.environ[var] = ",".join(p for p in v.split(",") if "[" not in p)
    import httpx
    payload = {"contents": [{"parts": [
        {"text": "Read the medicine brand name and strength printed on this "
                 "strip or box. Reply with only the printed text you can read."},
        {"inline_data": {"mime_type": media_type,
                         "data": base64.b64encode(image_bytes).decode()}},
    ]}]}
    last_error: str | None = None
    for key in keys:
        r = httpx.post(
            "https://generativelanguage.googleapis.com/v1beta/models/"
            "gemini-2.5-flash:generateContent",
            headers={"x-goog-api-key": key}, json=payload, timeout=60.0)
        if r.status_code == 200:
            return r.json()["candidates"][0]["content"]["parts"][0]["text"]
        last_error = (f"Gemini vision failed ({r.status_code}): "
                      f"{r.text[:200]}")
        if not is_retryable_status(r.status_code):
            raise RuntimeError(last_error)
        # Retryable (429/5xx): try the next key in the chain.
    raise RuntimeError(last_error)


def identify(dataset: Dataset, *, ocr_text: str | None = None,
             image_bytes: bytes | None = None,
             media_type: str = "image/jpeg") -> dict:
    """FR-12 entry point. Returns candidates; never a confirmed match."""
    if ocr_text:
        cands = candidates_from_text(dataset, ocr_text)
        return {"candidates": cands, "source": "ocr_text",
                "message": "Confirm a candidate before any check runs (FR-12)."
                if cands else "No brand matched that text — retake the photo or type the name."}
    if image_bytes:
        try:
            text = _gemini_extract_text(image_bytes, media_type)
        except RuntimeError as exc:
            return {"candidates": [], "source": "image",
                    "message": f"Vision read failed: {exc} No guess was made (FR-12)."}
        if text is None:
            return {"candidates": [], "source": "image",
                    "message": "No vision key configured: supply OCR text or type the "
                               "medicine name instead. No guess was made (FR-12)."}
        cands = candidates_from_text(dataset, text)
        return {"candidates": cands, "source": "gemini_vision", "extracted_text": text,
                "message": "Confirm a candidate before any check runs (FR-12)."
                if cands else "The name read from the photo matched no brand — retake or type it."}
    return {"candidates": [], "source": "none",
            "message": "Provide a photo, OCR text, or a typed medicine name."}
