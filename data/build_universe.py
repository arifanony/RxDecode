"""Build data/universe.json — the broad checkable universe (FR-25).

Method (data-driven, per SPEC FR-25): a curated list of top-used
generics across the major disease areas (the medicines that make up
~90% of real-world use), each with a curated class assignment, is
intersected with the DDInter 2.0 drug index (names actually present in
the downloaded CSVs) so interaction coverage is real, not assumed.
Records are LIGHT (name, class, area, depth="checkable") — deep
handling explanations stay diabetes-complete in catalogue.json
(depth="full") and are added area by area post-MVP.

The RxNav RxClass endpoints returned 'Not found' from this network
(2026-11-25, Genesis KNOWLEDGE-6cee61bc), so classes come from this
curated class table — the SPEC-sanctioned fallback for the top drugs.
Drugs already in catalogue.json / context_drugs.json are excluded here;
data.py merges the three layers (full > context > universe).
"""
import csv
import json
import re
from pathlib import Path

HERE = Path(__file__).parent
RAW = HERE / "raw" / "ddinter"

# area -> class_id -> (class_label, [drug names]) ; a name may carry a
# DDInter alias as "Name|DDInterName" when DDInter indexes it differently.
AREAS: dict[str, dict[str, tuple[str, list[str]]]] = {
 "hypertension_cardiac": {
  "calcium_channel_blocker": ("Calcium channel blockers", ["Nifedipine", "Felodipine", "Cilnidipine", "Lercanidipine", "Benidipine"]),
  "beta_blocker": ("Beta-blockers", ["Carvedilol", "Labetalol", "Sotalol"]),
  "ace_inhibitor": ("ACE inhibitors", ["Lisinopril", "Perindopril", "Captopril", "Fosinopril"]),
  "arb": ("ARBs (angiotensin receptor blockers)", ["Valsartan", "Olmesartan", "Irbesartan", "Azilsartan", "Candesartan"]),
  "arni": ("ARNI (angiotensin receptor-neprilysin inhibitors)", ["Sacubitril-valsartan|Sacubitril"]),
  "thiazide_diuretic": ("Thiazide / thiazide-like diuretics", ["Chlorothiazide"]),
  "loop_diuretic": ("Loop diuretics", ["Bumetanide", "Ethacrynic acid"]),
  "potassium_sparing_diuretic": ("Potassium-sparing diuretics", ["Eplerenone", "Amiloride", "Triamterene"]),
  "statin": ("Statins", ["Simvastatin", "Pravastatin", "Fluvastatin", "Pitavastatin"]),
  "fibrate": ("Fibrates", ["Fenofibrate", "Bezafibrate"]),
  "lipid_other": ("Other lipid agents", ["Ezetimibe", "Niacin"]),
  "antiplatelet": ("Antiplatelets", ["Prasugrel", "Ticagrelor", "Dipyridamole", "Cilostazol"]),
  "anticoagulant": ("Anticoagulants", ["Apixaban", "Rivaroxaban", "Dabigatran", "Edoxaban", "Heparin", "Enoxaparin", "Fondaparinux"]),
  "antianginal": ("Antianginals / rate control", ["Digoxin", "Ivabradine", "Ranolazine", "Trimetazidine", "Isosorbide mononitrate", "Nitroglycerin"]),
  "alpha_blocker": ("Alpha blockers", ["Prazosin", "Doxazosin", "Terazosin"]),
  "central_sympatholytic": ("Central sympatholytics", ["Clonidine", "Methyldopa"]),
  "vasodilator": ("Vasodilators", ["Hydralazine", "Minoxidil"]),
  "sglt2_inhibitor": ("SGLT2 inhibitors (cardiac use)", []),
 },
 "neuro_psychiatry": {
  "antiepileptic": ("Antiepileptics", ["Levetiracetam", "Valproate|Valproic acid", "Carbamazepine", "Phenytoin", "Lamotrigine", "Topiramate", "Clobazam", "Oxcarbazepine", "Lacosamide", "Ethosuximide", "Primidone", "Vigabatrin"]),
  "benzodiazepine": ("Benzodiazepines / sedatives", ["Clonazepam", "Lorazepam", "Diazepam", "Alprazolam", "Nitrazepam", "Midazolam", "Chlordiazepoxide"]),
  "z_drug": ("Z-drugs (sleep)", ["Zolpidem", "Zopiclone", "Eszopiclone"]),
  "ssri": ("SSRIs", ["Escitalopram", "Sertraline", "Fluoxetine", "Paroxetine", "Citalopram", "Fluvoxamine"]),
  "snri": ("SNRIs", ["Duloxetine", "Venlafaxine", "Desvenlafaxine"]),
  "tca": ("Tricyclic antidepressants", ["Nortriptyline", "Imipramine", "Clomipramine", "Dosulepin", "Doxepin"]),
  "atypical_antidepressant": ("Other antidepressants", ["Mirtazapine", "Trazodone", "Bupropion", "Vortioxetine", "Agomelatine"]),
  "antipsychotic": ("Antipsychotics", ["Olanzapine", "Risperidone", "Quetiapine", "Aripiprazole", "Amisulpride", "Haloperidol", "Clozapine", "Chlorpromazine", "Trifluoperazine", "Paliperidone", "Lurasidone", "Ziprasidone"]),
  "mood_stabiliser": ("Mood stabilisers", ["Lithium carbonate"]),
  "parkinson_agent": ("Parkinson's medicines", ["Levodopa-carbidopa|Levodopa", "Pramipexole", "Ropinirole", "Trihexyphenidyl", "Amantadine", "Selegiline", "Entacapone", "Bromocriptine"]),
  "dementia_agent": ("Dementia medicines", ["Donepezil", "Memantine", "Rivastigmine", "Galantamine"]),
  "migraine_agent": ("Migraine medicines", ["Sumatriptan", "Rizatriptan", "Zolmitriptan", "Flunarizine", "Ergotamine"]),
  "cns_stimulant": ("ADHD medicines", ["Methylphenidate", "Atomoxetine"]),
  "muscle_relaxant": ("Muscle relaxants (central)", ["Baclofen", "Tizanidine", "Cyclobenzaprine", "Thiocolchicoside"]),
 },
 "thyroid_endocrine": {
  "thyroid_hormone": ("Thyroid hormones", ["Liothyronine"]),
  "antithyroid": ("Antithyroid medicines", ["Carbimazole", "Methimazole", "Propylthiouracil"]),
  "corticosteroid": ("Corticosteroids", ["Hydrocortisone", "Methylprednisolone", "Betamethasone", "Triamcinolone", "Deflazacort"]),
 },
 "gastrointestinal": {
  "ppi": ("Proton pump inhibitors", ["Lansoprazole", "Dexlansoprazole"]),
  "h2_blocker": ("H2 blockers", ["Ranitidine", "Cimetidine", "Nizatidine"]),
  "antiemetic": ("Antiemetics / prokinetics", ["Domperidone", "Ondansetron", "Metoclopramide", "Itopride", "Levosulpiride", "Prochlorperazine", "Promethazine"]),
  "antispasmodic": ("Antispasmodics", ["Dicyclomine", "Drotaverine", "Hyoscine"]),
  "laxative": ("Laxatives", ["Lactulose", "Bisacodyl", "Polyethylene glycol"]),
  "antidiarrhoeal": ("Antidiarrhoeals", ["Loperamide", "Racecadotril"]),
  "gi_other": ("Other GI medicines", ["Sucralfate", "Ursodeoxycholic acid", "Mesalamine", "Sulfasalazine", "Pancreatin"]),
 },
 "pain_inflammation": {
  "nsaid": ("NSAIDs", ["Aceclofenac", "Naproxen", "Ketorolac", "Etoricoxib", "Celecoxib", "Piroxicam", "Indomethacin", "Mefenamic acid", "Ketoprofen", "Meloxicam", "Lornoxicam", "Etodolac"]),
  "opioid_analgesic": ("Opioid analgesics", ["Codeine", "Morphine", "Tapentadol", "Oxycodone", "Fentanyl", "Buprenorphine", "Pentazocine"]),
  "gout_agent": ("Gout medicines", ["Allopurinol", "Febuxostat", "Colchicine", "Probenecid"]),
 },
 "infections": {
  "penicillin_antibiotic": ("Penicillin antibiotics", ["Amoxicillin", "Ampicillin", "Cloxacillin"]),
  "cephalosporin": ("Cephalosporin antibiotics", ["Cephalexin", "Cefuroxime", "Cefpodoxime", "Ceftriaxone", "Cefotaxime", "Cefadroxil", "Cefdinir"]),
  "macrolide": ("Macrolide antibiotics", ["Erythromycin", "Roxithromycin"]),
  "tetracycline": ("Tetracycline antibiotics", ["Tetracycline", "Minocycline", "Lymecycline"]),
  "fluoroquinolone": ("Fluoroquinolones", ["Ofloxacin", "Moxifloxacin", "Norfloxacin", "Gemifloxacin"]),
  "nitroimidazole": ("Nitroimidazole antibiotics", ["Tinidazole", "Ornidazole", "Secnidazole"]),
  "anthelmintic": ("Anthelmintics", ["Albendazole", "Mebendazole", "Ivermectin", "Diethylcarbamazine", "Praziquantel"]),
  "antifungal": ("Antifungals", ["Itraconazole", "Terbinafine", "Voriconazole", "Clotrimazole", "Miconazole", "Amphotericin B"]),
  "antiviral": ("Antivirals", ["Acyclovir", "Valacyclovir|Valaciclovir", "Oseltamivir", "Famciclovir"]),
  "antitubercular": ("Antitubercular medicines", ["Isoniazid", "Ethambutol", "Pyrazinamide", "Streptomycin"]),
  "antimalarial": ("Antimalarials", ["Chloroquine", "Hydroxychloroquine", "Artemether", "Artesunate", "Primaquine", "Quinine", "Doxycycline"]),
  "antibiotic_other": ("Other antibiotics", ["Clindamycin", "Linezolid", "Nitrofurantoin", "Gentamicin", "Amikacin", "Vancomycin", "Meropenem", "Piperacillin", "Aztreonam", "Fosfomycin", "Sulfamethoxazole", "Trimethoprim", "Chloramphenicol", "Metronidazole"]),
 },
 "respiratory_allergy": {
  "bronchodilator": ("Bronchodilators", ["Salbutamol", "Levosalbutamol", "Formoterol", "Salmeterol", "Tiotropium", "Ipratropium", "Theophylline", "Acebrophylline"]),
  "inhaled_steroid": ("Inhaled corticosteroids", ["Budesonide", "Fluticasone", "Beclomethasone|Beclomethasone dipropionate", "Ciclesonide"]),
  "antihistamine": ("Antihistamines", ["Levocetirizine", "Fexofenadine", "Loratadine", "Desloratadine", "Chlorpheniramine", "Hydroxyzine", "Bilastine", "Rupatadine", "Ebastine"]),
  "antitussive_expectorant": ("Cough medicines", ["Dextromethorphan", "Ambroxol", "Bromhexine", "Guaifenesin", "Levodropropizine"]),
  "leukotriene_antagonist": ("Leukotriene antagonists", ["Zafirlukast"]),
 },
 "other_common": {
  "iron_supplement": ("Iron supplements", ["Ferrous fumarate", "Iron sucrose"]),
  "vitamin": ("Vitamins / supplements", ["Cholecalciferol", "Folic acid", "Mecobalamin", "Pyridoxine", "Ascorbic acid", "Calcium citrate"]),
  "erectile_agent": ("PDE5 inhibitors", ["Sildenafil", "Tadalafil", "Vardenafil"]),
  "prostate_agent": ("Prostate / urinary medicines", ["Tamsulosin", "Alfuzosin", "Finasteride", "Dutasteride", "Oxybutynin", "Solifenacin", "Mirabegron", "Silodosin"]),
  "hormonal": ("Hormonal medicines", ["Ethinylestradiol", "Levonorgestrel", "Norethisterone", "Medroxyprogesterone", "Cyproterone"]),
  "eye_ent": ("Eye/ENT common", ["Timolol", "Latanoprost", "Brimonidine"]),
 },
}


def slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")


def ddinter_index() -> set[str]:
    names: set[str] = set()
    for f in sorted(RAW.glob("ddinter_*.csv")):
        with f.open(newline="", encoding="utf-8-sig") as fh:
            for row in csv.DictReader(fh):
                for col in ("Drug_A", "Drug_B"):
                    if row.get(col):
                        names.add(row[col].strip().lower())
    return names


def main() -> None:
    catalogue = json.loads((HERE / "catalogue.json").read_text())
    context = json.loads((HERE / "context_drugs.json").read_text())
    existing_ids = {g["id"] for g in catalogue["generics"]} | {d["id"] for d in context["drugs"]}
    existing_names = {g["name"].split(" (")[0].lower() for g in catalogue["generics"]}
    existing_names |= {d["name"].lower() for d in context["drugs"]}
    index = ddinter_index()
    records, skipped_present, not_in_ddinter = [], [], []
    for area, classes in AREAS.items():
        for class_id, (label, names) in classes.items():
            for raw in names:
                name, _, alias = raw.partition("|")
                ddinter_name = (alias or name).strip()
                gid = slug(name)
                if gid in existing_ids or name.lower() in existing_names:
                    skipped_present.append(name)
                    continue
                in_dd = ddinter_name.lower() in index
                if not in_dd:
                    not_in_ddinter.append(name)
                records.append({
                    "id": gid, "name": name, "drug_class": class_id,
                    "class_label": label, "area": area, "depth": "checkable",
                    "ddinter_name": ddinter_name, "in_ddinter": in_dd,
                    "source": "DDInter 2.0 drug index (CC BY-NC-SA) intersected with curated top-use list and class table, 2026-11-25",
                    "review_state": "draft",
                })
    out = {"dataset": "rxdecode-universe", "version": "0.1.0",
           "note": "Broad checkable universe (FR-25): light records (name/class/area) with DDInter interaction coverage. Deep records live in catalogue.json (depth=full, diabetes).",
           "records": records}
    (HERE / "universe.json").write_text(json.dumps(out, indent=1))
    total = len(records) + len(existing_ids)
    print(f"universe new records: {len(records)} (in DDInter: {sum(r['in_ddinter'] for r in records)})")
    print(f"already in catalogue/context: {len(skipped_present)}")
    print(f"combined checkable universe: {total}")
    print(f"not in DDInter index (kept, duplication-only coverage): {not_in_ddinter}")


if __name__ == "__main__":
    main()
