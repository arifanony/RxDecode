"""M1 gates: catalogue, brands, interactions, RxNorm (DATA + BRANDS tasks)."""
import json
from pathlib import Path

from rxdecode.data import DATA_DIR, Dataset, RxNormNormaliser

DS = Dataset()

SPEC_CLASS_FAMILIES = {
    "biguanide", "sulfonylurea", "dpp4_inhibitor", "sglt2_inhibitor",
    "glp1_ra", "dual_gip_glp1", "thiazolidinedione",
    "alpha_glucosidase_inhibitor", "meglitinide",
}


def test_catalogue_counts_and_classes():
    counts = DS.counts()
    assert counts["generics"] == 30, counts
    classes = {g["drug_class"] for g in DS.generics.values() if not g.get("context_drug")}
    assert SPEC_CLASS_FAMILIES <= classes
    assert any(c.startswith("insulin_") for c in classes)  # insulins by profile


def test_every_catalogue_record_complete():
    for g in DS.generics.values():
        if g.get("context_drug"):
            continue
        assert g["source"] and g["review_state"] == "draft"
        assert g["mechanism"]
        assert set(g["handling"]) == {"absorption", "metabolism", "excretion"}
        assert g["side_effects"]


def test_rxcui_resolved_from_rxnav_cache():
    resolved = [g for g in DS.generics.values() if g.get("rxcui")]
    assert len(resolved) >= 25
    # India-only molecules honestly have no RxNorm entry.
    assert DS.substance("teneligliptin")["rxcui"] is None
    assert DS.substance("metformin")["rxcui"] == "6809"


def test_rxnorm_normaliser_offline():
    n = RxNormNormaliser(DS)
    assert n.rxcui_for("metformin") == "6809"          # catalogue-stored
    assert n.rxcui_for("sitagliptin") is not None        # cache/catalogue
    assert n.rxcui_for("teneligliptin") is None          # honest null, no guess
    assert n.class_for("glimepiride") == "sulfonylurea"
    assert n.rxcui_for("does_not_exist") is None


def test_brand_table_and_fdc_decomposition():
    assert DS.counts()["brands"] >= 60
    gp = DS.brands["glycomet_gp1"]
    comps = {c["generic"] for c in gp["components"]}
    assert comps == {"glimepiride", "metformin"}
    janumet = DS.brands["janumet_50_1000"]
    assert {c["generic"] for c in janumet["components"]} == {"sitagliptin", "metformin"}
    for b in DS.brands.values():
        assert b["source"] and b["review_state"] == "draft"
        for c in b["components"]:
            assert DS.substance(c["generic"]) is not None, (b["id"], c)


def test_interaction_dataset_real_ddinter_plus_curated():
    counts = DS.counts()
    assert counts["interactions"] >= 500, counts
    sources = [r["source"] for r in DS.interactions]
    assert any("DDInter 2.0" in s for s in sources)
    assert any("DailyMed" in s for s in sources)
    for r in DS.interactions:
        assert r["severity"] in {"Major", "Moderate", "Minor", "Unknown"}
        assert r["review_state"] == "draft" and r["source"]
    meta = json.loads((DATA_DIR / "interactions.json").read_text())
    assert meta["ddinter_total_rows_scanned"] > 200_000


def test_seed_loads_via_dataset_counts_printout():
    # AC-1: seed = the versioned files; counts are the printed check.
    c = DS.counts()
    print("seed counts:", c)
    assert c["generics"] == 30 and c["brands"] >= 60 and c["interactions"] >= 500


def test_broad_checkable_universe_fr25():
    c = DS.counts()
    # FR-25 target: ~250-400 checkable generics across disease areas.
    assert 250 <= c["checkable_universe"] <= 450, c
    areas = {g.get("area") for g in DS.generics.values() if g.get("area")}
    assert {"hypertension_cardiac", "neuro_psychiatry", "thyroid_endocrine",
            "gastrointestinal", "pain_inflammation", "infections",
            "respiratory_allergy"} <= areas
    # Neuro tablets are explicitly in scope (owner direction).
    for gid in ("levetiracetam", "valproate", "carbamazepine", "phenytoin",
                "escitalopram", "sertraline", "olanzapine", "risperidone",
                "quetiapine", "pregabalin", "levodopa_carbidopa", "donepezil",
                "sumatriptan", "clonazepam", "zolpidem", "lithium_carbonate"):
        assert DS.substance(gid) is not None, gid


def test_record_depth_marked():
    assert DS.substance("metformin")["depth"] == "full"       # diabetes-deep
    assert DS.substance("levetiracetam")["depth"] == "checkable"  # FR-25 light
    uni = json.loads((DATA_DIR / "universe.json").read_text())
    in_dd = sum(1 for r in uni["records"] if r["in_ddinter"])
    assert in_dd >= 250  # most universe records have real DDInter coverage


def test_data_files_exist():
    for name in ("catalogue.json", "brands.json", "interactions.json",
                 "context_drugs.json", "rxnorm_cache.json"):
        assert (Path(DATA_DIR) / name).exists(), name
