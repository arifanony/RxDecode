"""Build data/catalogue.json — the RxDecode T2D generic catalogue (FR-1).

Clinical content below is curated from FDA/DailyMed label facts (public
domain) and standard class pharmacology; every record is review_state
"draft" until a PharmD reviewer signs off (SPEC I4, Q4 open).
RxCUIs are resolved live from the RxNav API at build time and cached
into data/rxnorm_cache.json; drugs with no RxNorm entry (India-only
molecules) get rxcui=null — never a guessed value.
"""
import json
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).parent
LABEL = "openFDA/DailyMed drug label (public domain), curated 2026-11-25"

# id, name, class, atc, mechanism, absorption, metabolism, excretion, side effects
G = [
 ("metformin", "Metformin", "biguanide", "A10BA02",
  "Decreases liver glucose production and intestinal glucose absorption; improves insulin sensitivity.",
  "Absorbed from the gut; food delays and slightly reduces absorption.",
  "Not metabolised; excreted unchanged.",
  "Excreted unchanged in urine by tubular secretion; clearance falls as kidney function falls.",
  ["nausea", "diarrhoea", "abdominal discomfort", "vitamin B12 deficiency with long use", "lactic acidosis (rare, risk rises in kidney failure)"]),
 ("glimepiride", "Glimepiride", "sulfonylurea", "A10BB12",
  "Stimulates insulin release from pancreatic beta cells by blocking ATP-sensitive potassium channels.",
  "Completely absorbed from the gut; peak in 2-3 hours.",
  "Metabolised in the liver, mainly by CYP2C9.",
  "Metabolites excreted in urine (~60%) and faeces (~40%).",
  ["hypoglycaemia", "weight gain", "nausea", "dizziness"]),
 ("gliclazide", "Gliclazide", "sulfonylurea", "A10BB09",
  "Stimulates insulin release from pancreatic beta cells; modified-release form releases drug over 24 hours.",
  "Well absorbed; modified-release tablets peak later and last a full day.",
  "Extensively metabolised in the liver, mainly by CYP2C9.",
  "Metabolites excreted mainly in urine; inactive metabolites.",
  ["hypoglycaemia (less frequent than glibenclamide)", "weight gain", "GI upset"]),
 ("glipizide", "Glipizide", "sulfonylurea", "A10BB07",
  "Stimulates insulin release from pancreatic beta cells.",
  "Rapidly and completely absorbed; food delays absorption slightly.",
  "Metabolised in the liver, mainly by CYP2C9, to inactive metabolites.",
  "Metabolites excreted mainly in urine.",
  ["hypoglycaemia", "weight gain", "nausea"]),
 ("glibenclamide", "Glibenclamide (glyburide)", "sulfonylurea", "A10BB01",
  "Stimulates insulin release from pancreatic beta cells; long-acting with active metabolites.",
  "Well absorbed from the gut.",
  "Metabolised in the liver by CYP2C9 to weakly active metabolites.",
  "Metabolites excreted in urine and bile; effect can persist in kidney impairment.",
  ["hypoglycaemia (prolonged, higher risk in elderly/kidney impairment)", "weight gain"]),
 ("sitagliptin", "Sitagliptin", "dpp4_inhibitor", "A10BH01",
  "Blocks DPP-4, raising incretin (GLP-1/GIP) levels so insulin release rises and glucagon falls, glucose-dependently.",
  "Rapidly absorbed; peak in 1-4 hours; food has no meaningful effect.",
  "Largely not metabolised; minor CYP3A4/2C8 contribution.",
  "Excreted mostly unchanged in urine (~87%) by active tubular secretion.",
  ["nasopharyngitis", "headache", "pancreatitis (rare)"]),
 ("vildagliptin", "Vildagliptin", "dpp4_inhibitor", "A10BH02",
  "Blocks DPP-4, raising incretin levels and glucose-dependent insulin release.",
  "Rapidly absorbed; peak in ~1.7 hours.",
  "Mainly hydrolysed (not CYP-mediated) to an inactive metabolite.",
  "Metabolite and parent excreted mainly in urine.",
  ["dizziness", "headache", "peripheral oedema", "liver enzyme rise (monitor LFTs)"]),
 ("teneligliptin", "Teneligliptin", "dpp4_inhibitor", "A10BH08",
  "Blocks DPP-4, raising incretin levels; widely used in India and Japan.",
  "Absorbed with peak in 1-2 hours.",
  "Metabolised partly by CYP3A4 and flavin monooxygenase; about a third excreted unchanged.",
  "Excreted in urine and faeces.",
  ["hypoglycaemia when combined with sulfonylurea", "constipation", "headache"]),
 ("linagliptin", "Linagliptin", "dpp4_inhibitor", "A10BH05",
  "Blocks DPP-4, raising incretin levels; notable for biliary excretion, so no dose change in kidney impairment.",
  "Absorbed with peak in ~1.5 hours.",
  "Minor metabolism via CYP3A4; most drug excreted unchanged.",
  "Excreted mainly via bile/faeces (~85%); only ~5% in urine.",
  ["nasopharyngitis", "pancreatitis (rare)", "joint pain (rare)"]),
 ("saxagliptin", "Saxagliptin", "dpp4_inhibitor", "A10BH03",
  "Blocks DPP-4, raising incretin levels and glucose-dependent insulin release.",
  "Rapidly absorbed; peak in ~2 hours (active metabolite ~4 hours).",
  "Metabolised by CYP3A4/5 to an active metabolite (half the potency).",
  "Excreted in urine as parent and metabolite; dose reduced in kidney impairment.",
  ["upper respiratory infection", "headache", "increased hospitalisation for heart failure seen in one outcomes trial"]),
 ("dapagliflozin", "Dapagliflozin", "sglt2_inhibitor", "A10BK01",
  "Blocks SGLT2 in the kidney so glucose is excreted in urine; also benefits heart failure and kidney disease.",
  "Rapidly absorbed; peak in ~2 hours; food effect not clinically relevant.",
  "Metabolised mainly by UGT1A9 glucuronidation to an inactive metabolite.",
  "Metabolite excreted in urine; parent drug minimally in urine.",
  ["genital fungal infections", "urinary tract infections", "volume depletion/dizziness", "euglycaemic ketoacidosis (rare)"]),
 ("empagliflozin", "Empagliflozin", "sglt2_inhibitor", "A10BK03",
  "Blocks SGLT2 in the kidney so glucose is excreted in urine; proven cardiovascular and kidney benefits.",
  "Absorbed with peak in ~1.5 hours.",
  "Metabolised by glucuronidation (UGT enzymes) to inactive metabolites.",
  "Excreted in urine and faeces, largely unchanged.",
  ["genital fungal infections", "urinary tract infections", "volume depletion", "euglycaemic ketoacidosis (rare)"]),
 ("canagliflozin", "Canagliflozin", "sglt2_inhibitor", "A10BK02",
  "Blocks SGLT2 in the kidney so glucose is excreted in urine; weak SGLT1 effect in the gut.",
  "Absorbed with peak in 1-2 hours.",
  "Metabolised by UGT1A9/UGT2B4 glucuronidation to inactive metabolites.",
  "Excreted in faeces (~42%) and urine (~33%) as metabolites.",
  ["genital fungal infections", "volume depletion", "increased amputation signal in one trial (CANVAS)"]),
 ("remogliflozin", "Remogliflozin etabonate", "sglt2_inhibitor", "A10BK07",
  "Prodrug converted to remogliflozin, which blocks SGLT2 so glucose is excreted in urine; India-market molecule.",
  "Prodrug absorbed and converted rapidly; active drug peaks in ~1 hour.",
  "Metabolised by glucuronidation and CYP pathways.",
  "Excreted mainly in urine as metabolites.",
  ["urinary tract infections", "genital fungal infections", "hypoglycaemia when combined with sulfonylurea/insulin"]),
 ("semaglutide", "Semaglutide", "glp1_ra", "A10BJ06",
  "GLP-1 receptor agonist: glucose-dependent insulin release, less glucagon, slower stomach emptying, reduced appetite. Weekly injection or daily tablet.",
  "Injection: absorbed over 1-3 days. Oral: absorbed in the stomach, must be taken fasting with a small sip of water.",
  "Metabolised by proteolytic cleavage and beta-oxidation of the fatty-acid side chain; not one CYP pathway.",
  "Excreted in urine and faeces as metabolites; ~1 week half-life.",
  ["nausea", "vomiting", "diarrhoea", "delayed stomach emptying", "pancreatitis (rare)", "gallbladder disease"]),
 ("liraglutide", "Liraglutide", "glp1_ra", "A10BJ02",
  "GLP-1 receptor agonist given as a daily injection; glucose-dependent insulin release and appetite reduction.",
  "Absorbed slowly after subcutaneous injection; peak in 8-12 hours.",
  "Degraded by proteolysis like a large protein; no single organ clears it.",
  "Metabolites excreted in urine and faeces; intact drug barely detectable.",
  ["nausea", "vomiting", "diarrhoea", "pancreatitis (rare)"]),
 ("dulaglutide", "Dulaglutide", "glp1_ra", "A10BJ05",
  "GLP-1 receptor agonist given as a weekly injection; glucose-dependent insulin release and appetite reduction.",
  "Absorbed after subcutaneous injection; peak in ~48 hours.",
  "Degraded by general protein catabolism.",
  "Excreted as degradation products; half-life ~5 days.",
  ["nausea", "diarrhoea", "vomiting", "decreased appetite"]),
 ("tirzepatide", "Tirzepatide", "dual_gip_glp1", "A10BX16",
  "Dual GIP + GLP-1 receptor agonist (modelled separately from pure GLP-1 RAs per SPEC FR-1): strong glucose lowering and weight reduction, weekly injection.",
  "Absorbed after subcutaneous injection; peak in 8-72 hours.",
  "Metabolised by proteolytic cleavage, beta-oxidation of the fatty-diacid moiety, and amide hydrolysis.",
  "Metabolites excreted in urine and faeces; half-life ~5 days.",
  ["nausea", "diarrhoea", "vomiting", "decreased appetite", "delayed stomach emptying"]),
 ("pioglitazone", "Pioglitazone", "thiazolidinedione", "A10BG03",
  "PPAR-gamma agonist: improves insulin sensitivity in fat and muscle; slow onset over weeks.",
  "Absorbed with peak in ~2 hours; food delays slightly.",
  "Metabolised in the liver by CYP2C8 (major) and CYP3A4 to active metabolites.",
  "Excreted mainly in bile/faeces; metabolites also in urine.",
  ["weight gain", "fluid retention/oedema", "heart failure worsening", "bone fractures", "bladder cancer signal (avoid in active bladder cancer)"]),
 ("voglibose", "Voglibose", "alpha_glucosidase_inhibitor", "A10BF03",
  "Blocks alpha-glucosidase enzymes in the gut so carbohydrate digestion and glucose rise after meals are slowed; widely used in India.",
  "Minimally absorbed — acts locally in the gut.",
  "Not significantly metabolised systemically.",
  "Excreted largely unchanged in faeces.",
  ["flatulence", "abdominal bloating", "diarrhoea"]),
 ("acarbose", "Acarbose", "alpha_glucosidase_inhibitor", "A10BF01",
  "Blocks alpha-glucosidase enzymes in the gut, slowing carbohydrate digestion and post-meal glucose rise.",
  "Less than 2% absorbed as active drug; acts locally in the gut.",
  "Degraded by intestinal enzymes and gut bacteria.",
  "Excreted in faeces; absorbed fraction in urine.",
  ["flatulence", "diarrhoea", "abdominal pain", "liver enzyme rise (rare)"]),
 ("repaglinide", "Repaglinide", "meglitinide", "A10BX02",
  "Short-acting insulin secretagogue taken before meals; stimulates beta-cell insulin release via potassium channels (different binding site from sulfonylureas).",
  "Rapidly absorbed; peak in ~1 hour; short half-life (~1 hour).",
  "Metabolised in the liver by CYP3A4 and CYP2C8 to inactive metabolites.",
  "Metabolites excreted mainly in bile/faeces (~90%).",
  ["hypoglycaemia", "weight gain", "upper respiratory symptoms"]),
 ("nateglinide", "Nateglinide", "meglitinide", "A10BX03",
  "Short-acting insulin secretagogue taken before meals; fast on/fast off insulin release.",
  "Rapidly absorbed; peak within 1 hour.",
  "Metabolised in the liver, mainly by CYP2C9 (and CYP3A4), to weakly active metabolites.",
  "Metabolites excreted mainly in urine (~83%).",
  ["hypoglycaemia (less than sulfonylureas)", "weight gain", "dizziness"]),
 ("insulin_glargine", "Insulin glargine", "insulin_basal", "A10AE04",
  "Long-acting basal insulin: precipitates at body pH after injection and releases slowly over ~24 hours with no sharp peak.",
  "Slow, steady absorption from the injection depot; onset 1-2 hours, duration ~24 hours.",
  "Partly converted at the injection site and in circulation to active metabolite M1; then degraded like endogenous insulin.",
  "Degraded products cleared by liver and kidney; dose needs fall in kidney failure.",
  ["hypoglycaemia", "injection-site reactions", "weight gain"]),
 ("insulin_degludec", "Insulin degludec", "insulin_basal", "A10AE06",
  "Ultra-long-acting basal insulin: forms multi-hexamers at the injection site; duration beyond 42 hours, very flat profile.",
  "Slow absorption from the depot; steady state in 2-3 days.",
  "Degraded by proteolysis like endogenous insulin.",
  "Cleared by liver and kidney after degradation.",
  ["hypoglycaemia", "injection-site reactions", "weight gain"]),
 ("insulin_aspart", "Insulin aspart", "insulin_rapid", "A10AB05",
  "Rapid-acting mealtime insulin: onset 10-20 minutes, peak 1-3 hours, duration 3-5 hours.",
  "Absorbed quickly from subcutaneous tissue due to reduced self-association.",
  "Degraded by proteolysis like endogenous insulin.",
  "Cleared by liver and kidney after degradation.",
  ["hypoglycaemia", "injection-site reactions", "weight gain"]),
 ("insulin_lispro", "Insulin lispro", "insulin_rapid", "A10AB04",
  "Rapid-acting mealtime insulin: onset ~15 minutes, peak 0.5-1.5 hours, duration 3-5 hours.",
  "Absorbed quickly from subcutaneous tissue.",
  "Degraded by proteolysis like endogenous insulin.",
  "Cleared by liver and kidney after degradation.",
  ["hypoglycaemia", "injection-site reactions", "weight gain"]),
 ("insulin_regular", "Insulin regular (human)", "insulin_short", "A10AB01",
  "Short-acting human insulin: onset ~30 minutes, peak 2-4 hours, duration 6-8 hours; also the IV insulin used in hospitals.",
  "Absorbed from subcutaneous tissue over ~30 minutes.",
  "Degraded by proteolysis in liver, kidney and muscle.",
  "Cleared mainly by kidney and liver after degradation.",
  ["hypoglycaemia", "weight gain", "hypokalaemia at high doses"]),
 ("insulin_biphasic_human", "Biphasic human insulin 30/70", "insulin_mixed", "A10AD01",
  "Premixed human insulin: 30% regular + 70% NPH — covers meals and background in one injection, twice daily.",
  "Onset ~30 minutes; dual peaks from the two components; duration up to ~24 hours.",
  "Degraded by proteolysis like endogenous insulin.",
  "Cleared by liver and kidney after degradation.",
  ["hypoglycaemia", "weight gain", "injection-site reactions"]),
 ("insulin_detemir", "Insulin detemir", "insulin_basal", "A10AE05",
  "Long-acting basal insulin bound to albumin; duration up to 24 hours, often twice daily.",
  "Slow absorption; binds albumin in the depot and circulation.",
  "Degraded by proteolysis after dissociation from albumin.",
  "Cleared by liver and kidney after degradation.",
  ["hypoglycaemia", "injection-site reactions", "weight gain"]),
]

CLASS_LABELS = {
    "biguanide": "Biguanides",
    "sulfonylurea": "Sulfonylureas",
    "dpp4_inhibitor": "DPP-4 inhibitors",
    "sglt2_inhibitor": "SGLT2 inhibitors",
    "glp1_ra": "GLP-1 receptor agonists",
    "dual_gip_glp1": "Dual GIP/GLP-1 receptor agonists",
    "thiazolidinedione": "Thiazolidinediones",
    "alpha_glucosidase_inhibitor": "Alpha-glucosidase inhibitors",
    "meglitinide": "Meglitinides",
    "insulin_basal": "Insulins — basal (long-acting)",
    "insulin_rapid": "Insulins — rapid-acting",
    "insulin_short": "Insulins — short-acting",
    "insulin_mixed": "Insulins — premixed",
}


def resolve_rxcui(name: str) -> str | None:
    q = urllib.request.quote(name.split(" (")[0])
    url = f"https://rxnav.nlm.nih.gov/REST/rxcui.json?name={q}"
    try:
        with urllib.request.urlopen(url, timeout=20) as r:
            data = json.load(r)
        ids = data.get("idGroup", {}).get("rxnormId") or []
        return ids[0] if ids else None
    except Exception:
        return None


def main() -> None:
    cache_path = HERE / "rxnorm_cache.json"
    cache = json.loads(cache_path.read_text()) if cache_path.exists() else {}
    records = []
    for gid, name, cls, atc, mech, abso, metab, excr, effects in G:
        key = name.split(" (")[0]
        if key not in cache:
            cache[key] = resolve_rxcui(key)
            time.sleep(0.15)
        records.append({
            "id": gid,
            "name": name,
            "drug_class": cls,
            "class_label": CLASS_LABELS[cls],
            "atc": atc,
            "rxcui": cache[key],
            "mechanism": mech,
            "handling": {"absorption": abso, "metabolism": metab, "excretion": excr},
            "side_effects": effects,
            "source": LABEL,
            "review_state": "draft",
        })
    cache_path.write_text(json.dumps(cache, indent=1))
    out = {"dataset": "rxdecode-catalogue", "version": "0.1.0",
           "note": "All records review_state=draft (SPEC I4; no PharmD sign-off yet, Q4).",
           "generics": records}
    (HERE / "catalogue.json").write_text(json.dumps(out, indent=1))
    missing = [r["name"] for r in records if not r["rxcui"]]
    print(f"generics={len(records)} rxcui_resolved={len(records)-len(missing)} missing={missing}")


if __name__ == "__main__":
    main()
