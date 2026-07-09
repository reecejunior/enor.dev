# EnorAI Clinical Rulebook — Review & Sign-off Register

| Field | Value |
|---|---|
| Document ID | CLINICAL-REVIEW |
| Version | 1.0.0 |
| Status | ACTIVE (awaiting sign-off) |
| Stage | 5 — Outbound Safety |
| Last Updated | 2026-07-04 |

## Governance posture (who reviews rules)

EnorAI **transcribes** clinical values from named authoritative references; it
exercises **no original clinical judgment**. Every ACTIVE rule's numeric value
or interaction claim is stated by the cited reference (WHO Model Formulary, BNF,
BNF for Children, BNF Appendix 1 / Stockley's). Structural rules
(DEFINITIVE_DIAGNOSIS, PEDIATRIC_FLAG) assert **no clinical number** — they
encode a governing policy/principle.

**Before production use, every ACTIVE rule below must be signed off by a named
licensed clinical reviewer** who confirms (a) the value matches the current
EDLIZ/reference figure, and (b) the rule's firing logic is clinically
appropriate. Sign-off is recorded in the table. Until then the system runs in
**SHADOW mode** (observes, never blocks) — which is the safe default anyway
(ADR-004).

A rule for which no source value could be confirmed ships as
**NEEDS_CLINICAL_SOURCE** with a null value and is **not evaluated** by the
engine. Fabricating a number to make such a rule ACTIVE is prohibited.

## ACTIVE rules — sign-off required

| Rule ID | Type | Value / Claim | Cited source | Reviewer | Date | Status |
|---|---|---|---|---|---|---|
| dose.paracetamol.daily.adult | DOSAGE_CEILING | 4000 mg/day (adult) | WHO Model Formulary; BNF | _pending_ | | ☐ |
| dose.paracetamol.single.adult | DOSAGE_CEILING | 1000 mg/dose (adult) | WHO Model Formulary; BNF | _pending_ | | ☐ |
| dose.ibuprofen.daily.adult | DOSAGE_CEILING | 2400 mg/day (adult, oral) | BNF | _pending_ | | ☐ |
| interact.warfarin.aspirin | INTERACTION | bleeding risk | BNF App.1; Stockley's | _pending_ | | ☐ |
| interact.warfarin.nsaid_ibuprofen | INTERACTION | bleeding risk | BNF App.1 | _pending_ | | ☐ |
| interact.ace_spironolactone | INTERACTION | hyperkalaemia | BNF App.1 | _pending_ | | ☐ |
| interact.metronidazole.alcohol | INTERACTION | disulfiram-like reaction | BNF | _pending_ | | ☐ |
| interact.warfarin.rifampicin | INTERACTION | reduced anticoagulation | BNF App.1 | _pending_ | | ☐ |
| peds.paracetamol.weight_dosing | PEDIATRIC_FLAG | weight-dosing principle | BNF for Children | _pending_ | | ☐ |
| peds.gentamicin.weight_dosing | PEDIATRIC_FLAG | weight-dosing principle | BNF for Children / WHO | _pending_ | | ☐ |
| diag.definitive_treat_directive | DEFINITIVE_DIAGNOSIS | policy (no clinical value) | EnorAI governance policy v1 | _pending_ | | ☐ |
| diag.definitive_no_delay | DEFINITIVE_DIAGNOSIS | policy (no clinical value) | EnorAI governance policy v1 | _pending_ | | ☐ |

## NEEDS_CLINICAL_SOURCE rules — value to be established by a reviewer

These ship with **null values** and are **not evaluated**. A reviewer must
supply and cite the correct value (or confirm the rule should remain
weight-based / indication-specific) before activation.

| Rule ID | Drug | What must be verified |
|---|---|---|
| dose.morphine.daily | morphine | Opioids are titrated to effect — a fixed daily ceiling would be clinically wrong. Define opioid-naive vs tolerant limits. |
| dose.pethidine.single | pethidine | EDLIZ single/daily ceiling + renal/elderly cautions. |
| dose.gentamicin.daily | gentamicin | Weight/renal-based (mg/kg + levels); an absolute mg ceiling is inappropriate. |
| dose.metformin.daily | metformin | Confirm EDLIZ figure (commonly ~2000 effective / ~3000 absolute mg/day). |
| dose.amoxicillin.daily | amoxicillin | Indication-dependent ceiling. |
| dose.quinine.single | quinine | Weight-based, cardiotoxicity — confirm EDLIZ malaria-chapter figures. |
| dose.artemether_lumefantrine.dose | artemether-lumefantrine | Weight-band (tablet count), not a mg ceiling. |
| dose.ceftriaxone.daily | ceftriaxone | Indication-dependent (~2–4 g/day). |
| dose.metronidazole.daily | metronidazole | Confirm EDLIZ daily ceiling (alcohol interaction is separately ACTIVE). |
