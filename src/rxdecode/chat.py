"""Grounded chat (M3, FR-16/FR-22) — Clinivault pattern.

The model may only explain records the deterministic layers return.
With a Gemini key (environment only) the records are passed as the
sole context with a cite-or-abstain instruction; without a key, a
deterministic extractive composer builds the answer from the same
records, so the demo works keyless (FR-14). Abstention (FR-10) is a
successful outcome. The disclaimer is appended by the platform (I5),
never by the model.
"""
from __future__ import annotations

import re

from .checker import check as run_check
from .data import DISCLAIMER, Dataset
from .rag import RetrievalIndex, load_config, tokens

ABSTAIN = ("I don't have a record for that in the RxDecode dataset, so I "
           "can't answer from a cited source. Deep explanations cover Type 2 "
           "Diabetes medicines; interaction checking covers the top-used "
           "medicines across the major disease areas (FR-10, FR-25).")


def _relevant_chunks(index: RetrievalIndex, question: str, top_k: int = 4) -> list[dict]:
    cfg = load_config()
    mode = cfg.get("mode", "hybrid")
    hits = index.search(question, mode=mode, top_k=top_k)
    q_tokens = {t for t in tokens(question) if len(t) > 2}
    kept = []
    for h in hits:
        overlap = q_tokens & set(tokens(h["text"]))
        # A chunk is evidence only if it shares real content with the
        # question (keeps the extractive path honest without a model).
        if overlap:
            kept.append(h)
    return kept


def _extractive_answer(question: str, chunks: list[dict],
                       resolved: dict | None, dataset: Dataset) -> str:
    parts: list[str] = []
    if resolved is not None:
        rec = resolved["record"]
        if resolved["kind"] == "generic" and not rec.get("context_drug"):
            h = rec["handling"]
            parts.append(
                f"{rec['name']} is a {rec['class_label']} medicine. {rec['mechanism']} "
                f"How the body handles it — absorption: {h['absorption']} "
                f"Metabolism: {h['metabolism']} Excretion: {h['excretion']} "
                f"Common side effects: {', '.join(rec['side_effects'])}.")
        elif resolved["kind"] == "brand":
            comp = ", ".join(
                f"{dataset.substance(c['generic'])['name']} {c['strength']}"
                for c in rec["components"])
            parts.append(f"{rec['brand']} ({rec.get('company', '')}) contains {comp}.")
    seen = {resolved["record"]["id"]} if resolved else set()
    for h in chunks:
        if h["record_id"] in seen:
            continue
        seen.add(h["record_id"])
        parts.append(h["text"])
    return "\n\n".join(parts)


def _gemini_answer(question: str, context_records: list[dict]) -> str | None:
    """Gemini 2.5 Flash grounded generation; None on any failure.

    FR-26: the free key is tried first; on a limit error (429) or a
    server error (5xx) the paid fallback key is tried. An auth error
    (401/403) never triggers the fallback."""
    from .gemini import is_retryable_status, key_chain

    keys = key_chain()
    if not keys:
        return None
    try:
        import httpx
    except Exception:
        return None
    context = "\n".join(
        f"[{r['record_id']}] {r['text']} (source: {r['source']})"
        for r in context_records)
    prompt = (
        "You are RxDecode, an information explorer for qualified health "
        "professionals. Answer ONLY from the records below. Cite record "
        "ids like [gen_metformin] for every clinical claim. If the records "
        "do not answer the question, reply with exactly: ABSTAIN\n\n"
        f"Records:\n{context}\n\nQuestion: {question}")
    for key in keys:
        try:
            r = httpx.post(
                "https://generativelanguage.googleapis.com/v1beta/models/"
                "gemini-2.5-flash:generateContent",
                params={"key": key},
                json={"contents": [{"parts": [{"text": prompt}]}]},
                timeout=30.0, trust_env=False)
            r.raise_for_status()
            text = r.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
            return None if text == "ABSTAIN" else text
        except httpx.HTTPStatusError as exc:
            status = exc.response.status_code if exc.response is not None else 0
            if is_retryable_status(status):
                continue  # try the fallback key
            return None
        except Exception:
            return None
    return None


def _entity_tokens(dataset: Dataset) -> set[str]:
    """Tokens that name something in the dataset (medicines, brands,
    interaction partners like alcohol, classes)."""
    out: set[str] = set()
    for g in dataset.generics.values():
        out |= set(tokens(g["name"])) | set(tokens(g["id"].replace("_", " ")))
        out |= set(tokens(g["class_label"]))
    for b in dataset.brands.values():
        out |= set(tokens(b["brand"]))
    for r in dataset.interactions:
        for side in (r.get("a", ""), r.get("b", "")):
            out |= set(tokens(str(side).replace("_", " ")))
    return out


def _resolve_in_question(dataset: Dataset, question: str) -> dict | None:
    """Find a medicine mentioned in free text via word n-grams."""
    words = re.findall(r"[A-Za-z0-9][A-Za-z0-9\-\.]*", question)
    spans: set[str] = set()
    for n in range(1, 5):
        for i in range(len(words) - n + 1):
            spans.add(" ".join(words[i:i + n]))
    for span in sorted(spans, key=len, reverse=True):
        hit = dataset.resolve(span)
        if hit is not None:
            return hit
    return None


def ask(dataset: Dataset, index: RetrievalIndex, question: str) -> dict:
    """Answer a free-text question from records, or abstain (FR-10/16)."""
    resolved = _resolve_in_question(dataset, question)
    chunks = _relevant_chunks(index, question)
    q_tokens = set(tokens(question))
    # Abstain when nothing in the question names anything in the dataset
    # (e.g. a malaria drug) — retrieval noise is not evidence (FR-10).
    if resolved is None and not (q_tokens & _entity_tokens(dataset)):
        return {"answer": ABSTAIN, "abstained": True, "citations": [],
                "disclaimer": DISCLAIMER, "mode": "abstain"}
    if resolved is None and not chunks:
        return {"answer": ABSTAIN, "abstained": True, "citations": [],
                "disclaimer": DISCLAIMER, "mode": "abstain"}
    records = chunks
    gemini = _gemini_answer(question, records)
    if gemini is not None:
        answer, mode = gemini, "gemini-grounded"
    else:
        answer = _extractive_answer(question, chunks, resolved, dataset)
        mode = "extractive-keyless"
    citations = [{"record_id": h["record_id"], "source": h["source"]} for h in chunks]
    if resolved is not None:
        rec = resolved["record"]
        citations.insert(0, {"record_id": rec["id"], "source": rec["source"]})
    return {"answer": answer, "abstained": False, "citations": citations,
            "disclaimer": DISCLAIMER, "mode": mode}


def check_against_memory(dataset: Dataset, memory, user_id: str,
                         new_medicine: str, context: list[str] | None = None) -> dict:
    """FR-23: check a new medicine against the remembered list (I1:
    the remembered list is re-expanded and re-checked deterministically)."""
    recalled = memory.recall_medicine_list(user_id)
    names = list(recalled["medicines"]) + [new_medicine]
    report = run_check(dataset, names, context=context)
    return {"memory": recalled, "new_medicine": new_medicine, "report": report,
            "disclaimer": DISCLAIMER}
