"""M2 unit tests for the deterministic checker (CHECKER task)."""
from rxdecode.checker import check
from rxdecode.data import DISCLAIMER, Dataset

DS = Dataset()


def test_fdc_expansion_before_checking():
    r = check(DS, ["Glycomet-GP 2"])
    assert r["components"] == ["glimepiride", "metformin"]
    assert r["expanded"][0]["kind"] == "brand"


def test_major_first_ordering():
    r = check(DS, ["Eurepa 1", "Gemfibrozil", "Amaryl 1mg"])
    sevs = [i["severity"] for i in r["interactions"]]
    assert sevs == sorted(sevs, key={"Major": 0, "Moderate": 1, "Minor": 2, "Unknown": 3}.get)


def test_abstention_for_unknown_medicine():
    r = check(DS, ["Methotrexate"])
    assert r["unresolved"] == ["Methotrexate"]
    assert r["abstentions"] and "Methotrexate" in r["abstentions"][0]
    assert r["interactions"] == [] and r["duplications"] == []


def test_no_fabricated_interaction_for_clean_pair():
    r = check(DS, ["Volix 0.3", "Trajenta 5"])
    majors = [i for i in r["interactions"] if i["severity"] == "Major"]
    assert majors == []


def test_disclaimer_always_present():
    assert check(DS, ["Glycomet"])["disclaimer"] == DISCLAIMER


def test_check_is_fast_and_local():
    import time
    start = time.perf_counter()
    check(DS, ["Glycomet-GP 1", "Janumet 50/1000", "Forxiga 10",
               "Lantus", "Betaloc 50", "Lasix 40"])
    assert time.perf_counter() - start < 1.0  # NFR-1
