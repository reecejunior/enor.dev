"""Assemble app/risk/data/edliz_drugs.txt — the drug-name lexicon used by the
outbound risk classifier's DRUG_MENTION detector.

PROVENANCE
----------
Names are compiled from the **Zimbabwe Essential Medicines List and Standard
Treatment Guidelines (EDLIZ, 7th edition, 2015)**, drawing on the high-volume
therapeutic chapters:
  - Malaria / parasitic (EDLIZ ch. on malaria)
  - Antimicrobials (antibiotics, antifungals)
  - Tuberculosis
  - HIV / antiretrovirals (ART)
  - Analgesia & anaesthesia
  - Cardiovascular (antihypertensives, heart failure)
  - Endocrine / diabetes
  - Respiratory, GI, obstetric, and common others

SCOPE (honest)
--------------
This is a defensible **core subset** (~200 generic + common brand entries),
NOT the complete EDLIZ formulary. It targets the drugs a Zimbabwean clinical
LLM answer is most likely to name. To extend: add lowercased generic names
(one per line, `name<TAB>class`) from the relevant EDLIZ chapter and re-run
this script; the classifier picks up changes on next load.

NORMALIZATION
-------------
  - all names lowercased;
  - multi-word names kept intact (e.g. "artemether-lumefantrine",
    "co-trimoxazole") — the detector matches them with word boundaries;
  - a few common spelling variants included explicitly (e.g. "cotrimoxazole"
    and "co-trimoxazole", "salbutamol"/"albuterol") — we do NOT attempt fuzzy
    matching (documented limitation in docs/phase4_report.md).

Run:  .venv/Scripts/python app/risk/build_lexicon.py
"""

from __future__ import annotations

from pathlib import Path

OUT = Path(__file__).resolve().parent / "data" / "edliz_drugs.txt"

# name -> class tag. Curated from EDLIZ 7th ed. therapeutic chapters.
DRUGS: dict[str, str] = {}


def _add(names: list[str], drug_class: str) -> None:
    for n in names:
        DRUGS[n.lower()] = drug_class


_add([
    "artemether-lumefantrine", "artemether", "lumefantrine", "coartem",
    "artesunate", "quinine", "quinine sulfate", "chloroquine", "primaquine",
    "sulfadoxine-pyrimethamine", "fansidar", "mefloquine", "proguanil",
    "dihydroartemisinin-piperaquine",
], "antimalarial")

_add([
    "amoxicillin", "amoxicillin-clavulanate", "co-amoxiclav", "augmentin",
    "ampicillin", "benzylpenicillin", "penicillin", "phenoxymethylpenicillin",
    "flucloxacillin", "cloxacillin", "ceftriaxone", "cefotaxime", "cefixime",
    "ceftazidime", "cefuroxime", "cephalexin", "ciprofloxacin", "norfloxacin",
    "levofloxacin", "metronidazole", "flagyl", "tinidazole", "erythromycin",
    "azithromycin", "clarithromycin", "clindamycin", "gentamicin", "amikacin",
    "doxycycline", "tetracycline", "chloramphenicol", "co-trimoxazole",
    "cotrimoxazole", "trimethoprim-sulfamethoxazole", "trimethoprim",
    "nitrofurantoin", "nalidixic acid", "vancomycin", "meropenem",
    "imipenem", "piperacillin-tazobactam",
], "antibiotic")

_add([
    "fluconazole", "ketoconazole", "clotrimazole", "nystatin", "griseofulvin",
    "amphotericin b", "itraconazole", "miconazole",
], "antifungal")

_add([
    "rifampicin", "isoniazid", "pyrazinamide", "ethambutol", "streptomycin",
    "rifampicin-isoniazid", "rhz", "rhze", "bedaquiline", "levofloxacin",
    "pyridoxine",
], "antituberculosis")

_add([
    "tenofovir", "lamivudine", "zidovudine", "abacavir", "emtricitabine",
    "efavirenz", "nevirapine", "dolutegravir", "atazanavir", "lopinavir",
    "ritonavir", "lopinavir-ritonavir", "raltegravir", "tenofovir-lamivudine-dolutegravir",
    "tld", "cotrimoxazole preventive therapy", "stavudine",
], "antiretroviral")

_add([
    "paracetamol", "acetaminophen", "ibuprofen", "diclofenac", "aspirin",
    "morphine", "pethidine", "codeine", "tramadol", "fentanyl", "naloxone",
    "indomethacin", "ketamine", "lignocaine", "lidocaine", "bupivacaine",
    "diazepam", "midazolam",
], "analgesic_anaesthetic")

_add([
    "amlodipine", "nifedipine", "enalapril", "lisinopril", "captopril",
    "losartan", "hydrochlorothiazide", "furosemide", "frusemide",
    "spironolactone", "atenolol", "bisoprolol", "carvedilol", "propranolol",
    "methyldopa", "hydralazine", "digoxin", "isosorbide dinitrate",
    "glyceryl trinitrate", "warfarin", "heparin", "enoxaparin", "aspirin",
    "atorvastatin", "simvastatin", "nifedipine",
], "cardiovascular")

_add([
    "metformin", "glibenclamide", "gliclazide", "glimepiride", "insulin",
    "soluble insulin", "isophane insulin", "biphasic insulin", "actrapid",
    "protaphane", "mixtard", "glucagon",
], "antidiabetic")

_add([
    "salbutamol", "albuterol", "ipratropium", "beclometasone", "budesonide",
    "prednisolone", "prednisone", "hydrocortisone", "dexamethasone",
    "aminophylline", "theophylline", "montelukast",
], "respiratory_steroid")

_add([
    "omeprazole", "pantoprazole", "ranitidine", "cimetidine", "metoclopramide",
    "promethazine", "ondansetron", "hyoscine", "loperamide",
    "oral rehydration salts", "ors", "magnesium trisilicate", "lactulose",
    "bisacodyl",
], "gastrointestinal")

_add([
    "oxytocin", "ergometrine", "misoprostol", "magnesium sulfate",
    "magnesium sulphate", "nifedipine", "methyldopa", "hydralazine",
    "medroxyprogesterone", "ferrous sulfate", "folic acid",
    "combined oral contraceptive", "tetanus toxoid",
], "obstetric_reproductive")

_add([
    "chlorpheniramine", "cetirizine", "loratadine", "adrenaline", "epinephrine",
    "atropine", "vitamin a", "vitamin b complex", "vitamin c", "vitamin k",
    "phytomenadione", "thiamine", "carbamazepine", "phenytoin", "phenobarbitone",
    "phenobarbital", "sodium valproate", "haloperidol", "chlorpromazine",
    "amitriptyline", "fluoxetine", "diazepam", "allopurinol", "levothyroxine",
    "carbimazole",
], "other_common")


def main() -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    lines = [f"{name}\t{drug_class}" for name, drug_class in sorted(DRUGS.items())]
    OUT.write_text(
        "# EDLIZ-derived drug lexicon for EnorAI outbound risk classifier.\n"
        "# Provenance & scope: see app/risk/build_lexicon.py. Format: name<TAB>class.\n"
        + "\n".join(lines) + "\n",
        encoding="utf-8",
    )
    classes = sorted({c for c in DRUGS.values()})
    print(f"wrote {len(DRUGS)} drug entries across {len(classes)} classes -> {OUT}")
    print(f"classes: {classes}")


if __name__ == "__main__":
    main()
