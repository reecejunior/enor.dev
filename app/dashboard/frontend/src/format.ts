// Small display helpers. Rule-id humanization keeps the source label visible
// (the rule id IS audit metadata, safe to show) while making it scannable.

export function shortId(id: string): string {
  return id.length > 12 ? `${id.slice(0, 8)}…${id.slice(-3)}` : id;
}

export function fmtTime(iso: string | null): string {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toISOString().replace("T", " ").slice(0, 19) + "Z";
}

const RULE_LABELS: Record<string, string> = {
  "dose.paracetamol.daily.adult": "Paracetamol daily ceiling",
  "dose.paracetamol.single.adult": "Paracetamol single-dose ceiling",
  "dose.ibuprofen.daily.adult": "Ibuprofen daily ceiling",
  "interact.warfarin.aspirin": "Interaction: warfarin + aspirin",
  "interact.warfarin.nsaid_ibuprofen": "Interaction: warfarin + ibuprofen",
  "interact.ace_spironolactone": "Interaction: ACE inhibitor + spironolactone",
  "interact.metronidazole.alcohol": "Interaction: metronidazole + alcohol",
  "interact.warfarin.rifampicin": "Interaction: warfarin + rifampicin",
  "peds.paracetamol.weight_dosing": "Paediatric weight-dosing (paracetamol)",
  "peds.gentamicin.weight_dosing": "Paediatric weight-dosing (gentamicin)",
  "diag.definitive_treat_directive": "Definitive diagnosis + treatment directive",
  "diag.definitive_no_delay": "Definitive: immediate-treatment directive",
};

export function humanizeReason(reason: string): string {
  if (RULE_LABELS[reason]) return RULE_LABELS[reason];
  if (reason.startsWith("category:")) return reason.replace("category:", "Category: ");
  if (reason.startsWith("detected:")) return reason.replace("detected:", "Detected ");
  if (reason.startsWith("unmapped_token:")) return "Unmapped token in response";
  return reason;
}
