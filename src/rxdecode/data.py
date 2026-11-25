"""Data layer (M1): catalogue, brands, interactions, RxNorm normalisation.

All datasets are versioned JSON files in <repo>/data, loaded once into
memory. The check path never calls the network (NFR-1); RxNorm lookups
go through a local cache file and are used at build/enrichment time
only (FR-4).
"""
from __future__ import annotations

import json
import os
import urllib.request
from pathlib import Path

DATA_DIR = Path(os.environ.get("RXDECODE_DATA_DIR", Path(__file__).resolve().parents[2] / "data"))

DISCLAIMER = "This is not medical advice. Please check with your doctor."

# Class groups used by interaction-record matching (checker).
INSULIN_CLASSES = {"insulin_basal", "insulin_rapid", "insulin_short", "insulin_mixed"}


def _load(name: str) -> dict:
    return json.loads((DATA_DIR / name).read_text())


class Dataset:
    """In-memory view over the versioned data files."""

    def __init__(self) -> None:
        catalogue = _load("catalogue.json")
        self.generics: dict[str, dict] = {}
        for g in catalogue["generics"]:
            self.generics[g["id"]] = {**g, "depth": "full"}
        context = _load("context_drugs.json")
        for d in context["drugs"]:
            self.generics.setdefault(d["id"], {
                "id": d["id"], "name": d["name"], "drug_class": d["drug_class"],
                "class_label": d["class_label"], "context_drug": True,
                "depth": "checkable",
                "source": "RxDecode context-drug registry (FR-9 co-medicines)",
                "review_state": "draft",
            })
        # FR-25 broad checkable universe: light records (name/class/area).
        universe_path = DATA_DIR / "universe.json"
        if universe_path.exists():
            universe = json.loads(universe_path.read_text())
            for r in universe["records"]:
                self.generics.setdefault(r["id"], {
                    **r, "context_drug": True, "depth": "checkable",
                })
        brands = _load("brands.json")
        self.brands: dict[str, dict] = {b["id"]: b for b in brands["brands"]}
        interactions = _load("interactions.json")
        self.interactions: list[dict] = interactions["records"]
        self.interaction_meta = {k: v for k, v in interactions.items() if k != "records"}
        # Indexes so /v1/check stays sub-second at universe scale (NFR-1):
        # drug_drug records indexed by each side's match target.
        self._pair_index: dict[str, list[dict]] = {}
        self.food_records: list[dict] = []
        self.flag_records: list[dict] = []
        for rec in self.interactions:
            if rec["type"] == "drug_drug":
                self._pair_index.setdefault(rec["a"], []).append(rec)
                self._pair_index.setdefault(rec["b"], []).append(rec)
            elif rec["type"] == "drug_food":
                self.food_records.append(rec)
            elif rec["type"] == "context_flag":
                self.flag_records.append(rec)

    def pair_candidates(self, sid_a: str, sid_b: str) -> list[dict]:
        """drug_drug records that could match a pair (indexed lookup)."""
        seen: dict[str, dict] = {}
        for sid in (sid_a, sid_b):
            for target in self.groups_of(sid):
                for rec in self._pair_index.get(target, []):
                    seen[rec["id"]] = rec
        return list(seen.values())

    # -- substance helpers -------------------------------------------------
    def substance(self, sid: str) -> dict | None:
        return self.generics.get(sid)

    def groups_of(self, sid: str) -> set[str]:
        """Match targets a substance answers to: its id, class, and groups."""
        g = self.generics.get(sid)
        if g is None:
            return set()
        targets = {sid, g["drug_class"]}
        if g["drug_class"] in INSULIN_CLASSES:
            targets.add("insulin_any")
        if not g.get("context_drug"):
            targets.add("antidiabetic_any")
        return targets

    # -- lookup ------------------------------------------------------------
    def resolve(self, query: str) -> dict | None:
        """Resolve a user-supplied name (brand or generic) to a record.

        Returns {"kind": "brand"|"generic", "record": ...} or None.
        Matching is case-insensitive substring on names, exact first.
        """
        q = " ".join(query.strip().lower().split())
        if not q:
            return None
        for b in self.brands.values():
            if b["brand"].lower() == q:
                return {"kind": "brand", "record": b}
        for g in self.generics.values():
            if g["name"].lower() == q or g["id"] == q:
                return {"kind": "generic", "record": g}
        if len(q) < 3:
            return None  # too short for substring matching ("is" -> Istamet)
        import re as _re
        bounded = lambda text: _re.search(  # noqa: E731 - word-boundary match
            r"(?<![a-z0-9])" + _re.escape(q) + r"(?![a-z0-9])", text) is not None
        brand_hits = [b for b in self.brands.values() if bounded(b["brand"].lower())]
        if brand_hits:
            return {"kind": "brand", "record": min(brand_hits, key=lambda b: len(b["brand"]))}
        gen_hits = [g for g in self.generics.values()
                    if bounded(g["name"].lower()) or bounded(g["id"].replace("_", " "))]
        if gen_hits:
            return {"kind": "generic", "record": gen_hits[0]}
        return None

    def search(self, query: str, limit: int = 10) -> list[dict]:
        q = query.strip().lower()
        out: list[dict] = []
        for b in self.brands.values():
            if q in b["brand"].lower():
                out.append({"kind": "brand", "id": b["id"], "name": b["brand"],
                            "company": b.get("company", "")})
        for g in self.generics.values():
            if q in g["name"].lower() or q in g["drug_class"].replace("_", " "):
                out.append({"kind": "generic", "id": g["id"], "name": g["name"],
                            "company": g["class_label"]})
        return out[:limit]

    def expand(self, resolved: dict) -> list[str]:
        """FR-5: expand a resolved brand/generic into component generic ids."""
        if resolved["kind"] == "generic":
            return [resolved["record"]["id"]]
        return [c["generic"] for c in resolved["record"]["components"]]

    def counts(self) -> dict:
        return {
            "generics": sum(1 for g in self.generics.values() if not g.get("context_drug")),
            "context_drugs": sum(1 for g in self.generics.values() if g.get("context_drug")),
            "checkable_universe": len(self.generics),
            "brands": len(self.brands),
            "interactions": len(self.interactions),
        }


class RxNormNormaliser:
    """FR-4: name -> RxCUI via the RxNav API, with a local JSON cache.

    Designed for offline operation: cache hits and catalogue-stored
    RxCUIs are returned without any network call; a failed lookup
    returns None rather than raising or guessing.
    """

    def __init__(self, dataset: Dataset, cache_path: Path | None = None):
        self.dataset = dataset
        self.cache_path = cache_path or (DATA_DIR / "rxnorm_cache.json")
        self.cache: dict[str, str | None] = {}
        if self.cache_path.exists():
            self.cache = json.loads(self.cache_path.read_text())

    def rxcui_for(self, generic_id: str, allow_network: bool = False) -> str | None:
        g = self.dataset.substance(generic_id)
        if g is None:
            return None
        if g.get("rxcui"):
            return g["rxcui"]
        name = g["name"].split(" (")[0]
        if name in self.cache:
            return self.cache[name]
        if not allow_network:
            return None
        try:
            q = urllib.request.quote(name)
            with urllib.request.urlopen(
                    f"https://rxnav.nlm.nih.gov/REST/rxcui.json?name={q}", timeout=15) as r:
                data = json.load(r)
            ids = data.get("idGroup", {}).get("rxnormId") or []
            self.cache[name] = ids[0] if ids else None
        except Exception:
            self.cache[name] = None
        self.cache_path.write_text(json.dumps(self.cache, indent=1))
        return self.cache[name]

    def class_for(self, generic_id: str) -> str | None:
        """RxClass-style class: the catalogue class mapping powers FR-7.

        (The RxNav RxClass endpoints returned 'Not found' from this
        network on 2026-11-25 — recorded as Genesis KNOWLEDGE — so the
        versioned catalogue class + ATC code is the shipped mapping.)
        """
        g = self.dataset.substance(generic_id)
        return g["drug_class"] if g else None


_DATASET: Dataset | None = None


def get_dataset() -> Dataset:
    global _DATASET
    if _DATASET is None:
        _DATASET = Dataset()
    return _DATASET
