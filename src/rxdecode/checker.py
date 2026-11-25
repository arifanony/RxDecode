"""Deterministic checker engine (M2, FR-5..FR-10).

Pure code over the dataset — no model judgement (I1). Every check runs
on FDC-expanded component generics, never on brand names (I3).
"""
from __future__ import annotations

from itertools import combinations

from .data import DISCLAIMER, Dataset

SEVERITY_ORDER = {"Major": 0, "Moderate": 1, "Minor": 2, "Unknown": 3}

# FR-7(c): named same-pathway pairs that must be flagged even though the
# two classes differ.
NAMED_PATHWAY_PAIRS = [
    ({"sulfonylurea"}, {"meglitinide"},
     "Both stimulate insulin release from beta cells; together they add hypoglycaemia risk without a complementary benefit."),
    ({"dpp4_inhibitor"}, {"glp1_ra", "dual_gip_glp1"},
     "DPP-4 inhibitors and incretin agonists act on the same pathway; guidelines do not recommend combining them."),
    ({"glp1_ra"}, {"dual_gip_glp1"},
     "A dual GIP/GLP-1 agonist already provides GLP-1 agonism; adding a GLP-1 RA duplicates the pathway."),
    ({"ace_inhibitor"}, {"arb"},
     "Dual renin-angiotensin blockade: duplication of pathway with added kidney/potassium risk."),
]


def _matches(target: str, sid: str, dataset: Dataset) -> bool:
    return target in dataset.groups_of(sid)


def check(dataset: Dataset, names: list[str], context: list[str] | None = None,
          include_food: bool = True) -> dict:
    """Run the full combined check for 1-6 medicines (brand or generic names)."""
    context = context or []
    unresolved: list[str] = []
    components: list[dict] = []          # one entry per selected medicine, expanded
    flat: list[str] = []                 # all component generic ids, with repeats
    for name in names:
        resolved = dataset.resolve(name)
        if resolved is None:
            unresolved.append(name)
            continue
        comp_ids = dataset.expand(resolved)
        components.append({
            "input": name,
            "kind": resolved["kind"],
            "record_id": resolved["record"]["id"],
            "components": [
                {"id": cid, "name": dataset.substance(cid)["name"],
                 "class": dataset.substance(cid)["drug_class"],
                 "class_label": dataset.substance(cid)["class_label"]}
                for cid in comp_ids
            ],
        })
        flat.extend(comp_ids)

    unique = sorted(set(flat))
    report: dict = {
        "inputs": names,
        "expanded": components,
        "components": unique,
        "unresolved": unresolved,
        "interactions": [],
        "duplications": [],
        "food": [],
        "context_flags": [],
        "abstentions": [],
        "disclaimer": DISCLAIMER,
    }
    if unresolved:
        report["abstentions"].append(
            "Not in the RxDecode dataset (outside the Type 2 Diabetes MVP scope): "
            + ", ".join(unresolved) + ". No check was performed for these (FR-10).")

    # FR-6: pair interactions (record targets may be ids, classes or groups).
    seen_records: set[str] = set()
    for a, b in combinations(unique, 2):
        for rec in dataset.interactions:
            if rec["type"] != "drug_drug" or rec["id"] in seen_records:
                continue
            if ((_matches(rec["a"], a, dataset) and _matches(rec["b"], b, dataset))
                    or (_matches(rec["a"], b, dataset) and _matches(rec["b"], a, dataset))):
                seen_records.add(rec["id"])
                report["interactions"].append({**rec, "pair": [a, b]})
    report["interactions"].sort(key=lambda r: SEVERITY_ORDER.get(r["severity"], 9))

    # FR-8: food / alcohol records for any selected component.
    if include_food:
        seen_food: set[str] = set()
        for sid in unique:
            for rec in dataset.interactions:
                if rec["type"] != "drug_food" or rec["id"] in seen_food:
                    continue
                if _matches(rec["a"], sid, dataset):
                    seen_food.add(rec["id"])
                    report["food"].append({**rec, "for": sid})
        report["food"].sort(key=lambda r: SEVERITY_ORDER.get(r["severity"], 9))

    # FR-7(a): same generic more than once (via brands/FDC + standalone).
    for sid in unique:
        if flat.count(sid) > 1:
            report["duplications"].append({
                "type": "same_generic",
                "generics": [sid],
                "detail": f"{dataset.substance(sid)['name']} appears {flat.count(sid)} times "
                          "across the selected medicines (same salt under different brands, "
                          "or an FDC plus a standalone tablet) — duplicate therapy.",
                "source": "RxDecode duplicate-therapy rule FR-7(a)",
            })

    # FR-7(b): two generics of the same class. Insulin profile classes are
    # compared per profile: basal+rapid is a legitimate regimen, two
    # basals are not.
    by_class: dict[str, list[str]] = {}
    for sid in unique:
        by_class.setdefault(dataset.substance(sid)["drug_class"], []).append(sid)
    for cls, members in sorted(by_class.items()):
        if len(members) > 1:
            report["duplications"].append({
                "type": "same_class",
                "generics": members,
                "detail": f"{len(members)} medicines from the same class "
                          f"({dataset.substance(members[0])['class_label']}): "
                          + ", ".join(dataset.substance(m)["name"] for m in members)
                          + " — duplicate therapy.",
                "source": "RxDecode duplicate-therapy rule FR-7(b)",
            })

    # FR-7(c): named same-pathway pairs.
    class_set = {dataset.substance(sid)["drug_class"] for sid in unique}
    for left, right, detail in NAMED_PATHWAY_PAIRS:
        if class_set & left and class_set & right:
            report["duplications"].append({
                "type": "same_pathway",
                "generics": [sid for sid in unique
                             if dataset.substance(sid)["drug_class"] in left | right],
                "detail": detail,
                "source": "RxDecode duplicate-therapy rule FR-7(c)",
            })

    # FR-9: context flags triggered by caller-supplied context.
    for rec in dataset.interactions:
        if rec["type"] != "context_flag" or rec["trigger"] not in context:
            continue
        hit = [sid for sid in unique if _matches(rec["applies_to"], sid, dataset)]
        if hit:
            report["context_flags"].append({**rec, "for": hit})

    return report
