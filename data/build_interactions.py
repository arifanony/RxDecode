"""Build data/interactions.json (FR-3).

Merges:
  1. DDInter 2.0 bulk CSVs (downloaded 2026-11-25 from
     https://ddinter2.scbdd.com/static/media/download/ddinter_downloads_code_<A|B|D|H|L|P|R|V>.csv,
     CC BY-NC-SA — non-commercial MVP/demo use only, SPEC licence boundary),
     filtered to pairs where BOTH drugs are RxDecode substances
     (catalogue generics + context drugs). The bulk files carry the
     severity Level only — no mechanism/management text — and records
     built from them say exactly that.
  2. The curated seed (data/interactions_seed.json): priority pairs,
     food/alcohol records and context flags with mechanism/management
     curated from openFDA/DailyMed labels. Where a curated record and a
     DDInter record describe the same specific pair, the curated record
     wins and the DDInter duplicate is dropped (counted below).

Raw CSVs live in data/raw/ddinter/ (git-ignored; re-downloadable from
the URL above). Nothing here invents a DDInter row.
"""
import csv
import json
from pathlib import Path

HERE = Path(__file__).parent
RAW = HERE / "raw" / "ddinter"

ALIASES = {
    "glyburide": "glibenclamide",
    "insulin human": "insulin_regular",
    "insulin, human": "insulin_regular",
    "remogliflozin etabonate": "remogliflozin",
    "acetaminophen": "paracetamol",
    "thyroxine": "levothyroxine",
}


def name_map() -> dict[str, str]:
    catalogue = json.loads((HERE / "catalogue.json").read_text())
    context = json.loads((HERE / "context_drugs.json").read_text())
    universe = json.loads((HERE / "universe.json").read_text())
    m: dict[str, str] = {}
    for g in catalogue["generics"]:
        m[g["name"].split(" (")[0].lower()] = g["id"]
    for d in context["drugs"]:
        m[d["name"].lower()] = d["id"]
    for r in universe["records"]:
        m[r["name"].lower()] = r["id"]
        if r.get("ddinter_name"):
            m[r["ddinter_name"].lower()] = r["id"]
    m.update(ALIASES)
    return m


def main() -> None:
    names = name_map()
    seed = json.loads((HERE / "interactions_seed.json").read_text())
    curated_pairs = {
        frozenset((r["a"], r["b"]))
        for r in seed["records"] if r["type"] == "drug_drug"
        and r["a"] in names.values() and r["b"] in names.values()
    }
    ddinter: dict[frozenset, dict] = {}
    files = sorted(RAW.glob("ddinter_*.csv"))
    total_rows = 0
    for f in files:
        with f.open(newline="", encoding="utf-8-sig") as fh:
            for row in csv.DictReader(fh):
                total_rows += 1
                a = names.get((row.get("Drug_A") or "").strip().lower())
                b = names.get((row.get("Drug_B") or "").strip().lower())
                if not a or not b or a == b:
                    continue
                key = frozenset((a, b))
                if key in curated_pairs or key in ddinter:
                    continue
                level = (row.get("Level") or "Unknown").strip().title()
                ddinter[key] = {
                    "id": f"ddi_{a}_{b}",
                    "type": "drug_drug",
                    "a": a, "b": b,
                    "severity": level,
                    "mechanism": "Mechanism text is not included in the DDInter 2.0 bulk download; the severity level is as published by DDInter.",
                    "management": "Manage per standard clinical references and the source record.",
                    "source": "DDInter 2.0 bulk download (CC BY-NC-SA), ddinter2.scbdd.com, 2026-11-25",
                    "review_state": "draft",
                }
    records = list(seed["records"]) + sorted(ddinter.values(), key=lambda r: r["id"])
    out = {
        "dataset": "rxdecode-interactions", "version": "0.1.0",
        "note": "DDInter records are severity-only (bulk download carries no mechanism text) and CC BY-NC-SA: free MVP/demo use only; must be swapped before any commercial use (SPEC Constraints). Curated records are sourced from openFDA/DailyMed labels. All review_state=draft.",
        "ddinter_total_rows_scanned": total_rows,
        "records": records,
    }
    (HERE / "interactions.json").write_text(json.dumps(out, indent=1))
    from collections import Counter
    print("files:", len(files), "rows scanned:", total_rows)
    print("ddinter pairs kept:", len(ddinter), "| curated records:", len(seed["records"]))
    print("severities:", Counter(r["severity"] for r in records))


if __name__ == "__main__":
    main()
