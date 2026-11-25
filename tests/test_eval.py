"""Frozen evaluation set (NFR-5, AC-2, AC-3) — EVALSET task gate."""
import json
from pathlib import Path

from rxdecode.checker import check
from rxdecode.data import Dataset

DS = Dataset()
EVAL = json.loads((Path(__file__).parent.parent / "evaluation" / "eval_set.json").read_text())


def _run(case):
    return check(DS, case["inputs"], context=case.get("context", []))


def test_all_eval_cases():
    failures = []
    for case in EVAL["cases"]:
        r = _run(case)
        exp = case["expect"]
        try:
            for gid in exp.get("duplications_same_generic", []):
                assert any(d["type"] == "same_generic" and d["generics"] == [gid]
                           for d in r["duplications"]), f"same_generic {gid}"
            for members in [exp["duplications_same_class"]] if "duplications_same_class" in exp else []:
                assert any(d["type"] == "same_class" and set(d["generics"]) == set(members)
                           for d in r["duplications"]), f"same_class {members}"
            for dtype in exp.get("duplication_types", []):
                assert any(d["type"] == dtype for d in r["duplications"]), dtype
            for rid in exp.get("interaction_ids", []):
                assert any(i["id"] == rid for i in r["interactions"]), rid
            for fid in exp.get("food_ids", []):
                assert any(i["id"] == fid for i in r["food"]), fid
            for fid in exp.get("flag_ids", []):
                assert any(f["id"] == fid for f in r["context_flags"]), fid
            for name in exp.get("abstains", []):
                assert name in r["unresolved"] and r["abstentions"], name
            if exp.get("no_major_interactions"):
                assert not [i for i in r["interactions"] if i["severity"] == "Major"]
            for cls in exp.get("no_duplication_classes", []):
                assert not [d for d in r["duplications"]
                            if any(DS.substance(g)["drug_class"] == cls for g in d["generics"])
                            ], cls
        except AssertionError as exc:
            failures.append(f"{case['id']}: {exc}")
    assert not failures, "\n".join(failures)


def test_eval_set_size():
    assert len(EVAL["cases"]) >= 15
