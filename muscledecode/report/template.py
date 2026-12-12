"""§5–6 Deterministic report in Catalan. The LLM only fills two paragraphs; without it they stay as gaps."""

GAP = "[A completar per l'especialista]"
SIDE = {"R": "D", "L": "E"}
REGION = {"pelvis": "Pelvis", "thigh": "Cuixa", "leg": "Cama"}
LIMITATIONS = (
    "Model de segmentació d'adults: una part dels músculs esperats no es troba i surt com a «no avaluable».",
    "El greix s'estima amb T1, no es mesura amb Dixon.",
    "Els signes S1–S3 només estan descrits a les fitxes per a COL6 i el poden afavorir.",
    "Les fonts de TK2 i TPM3 són majoritàriament de cohorts adultes.",
    "La compatibilitat ordena fitxes publicades per semblança: no és una probabilitat ni un diagnòstic.",
)


def muscle_name(muscle, sheets):
    catalan = {m["id"]: m["ca"] for m in sheets["muscles"]}
    return catalan.get(muscle, muscle.replace("_", " "))


def _cell(r):
    if r is None:
        return "—"
    return "no avaluable" if r.grade is None else f"{r.grade} ({r.fat_pct:.0f} %)" + ("" if r.stable else " ·")


def listed(results, sheets):
    """{'affected', 'spared', 'not_evaluable'}: "Gluti major D, ..." or "cap"."""
    def names(test):
        return ", ".join(sorted({f"{muscle_name(r.muscle, sheets)} {SIDE[r.side]}" for r in results if test(r)})) or "cap"
    return {"affected": names(lambda r: r.grade is not None and r.grade >= 2),
            "spared": names(lambda r: r.grade is not None and r.grade <= 1),
            "not_evaluable": names(lambda r: r.not_evaluable)}


def render(results, signs, comparison, paragraphs, passages, removed, sheets):
    by = {(r.muscle, r.side): r for r in results}
    name = lambda m: muscle_name(m, sheets)  # noqa: E731
    lines = ["# Informe de RM muscular", "",
             "*Eina de suport per a l'especialista. No és un diagnòstic: el revisa i el signa el metge.*", "",
             "## Graus per múscul (Mercuri 0–4, % de greix estimat)", "",
             "| Regió | Múscul | D | E |", "|---|---|---|---|"]
    order = {"pelvis": 0, "thigh": 1, "leg": 2}
    for muscle, region in sorted({(r.muscle, r.region) for r in results}, key=lambda x: (order.get(x[1], 3), x[0])):
        lines.append(f"| {REGION.get(region, region)} | {name(muscle)} | "
                     f"{_cell(by.get((muscle, 'R')))} | {_cell(by.get((muscle, 'L')))} |")
    lines += ["", "· = el grau canvia si els llindars es mouen ±10 %.", ""]

    groups = listed(results, sheets)
    lines += [f"**Afectats (grau ≥ 2):** {groups['affected']}", "",
              f"**Conservats (grau ≤ 1):** {groups['spared']}", "",
              f"**No avaluables:** {groups['not_evaluable']}", ""]

    sign_label = {s["id"]: s["label_ca"] for s in sheets["signs"]}
    value = {True: "sí", False: "no", None: "no calculable"}
    lines += ["## Signes orientatius", ""] + [f"- {s} · {sign_label.get(s, s)}: {value[v]}" for s, v in signs.items()]
    lines += ["", "## Resum de les troballes", "", paragraphs.get("summary") or GAP, "",
              "## Patró compatible amb", ""]
    if not comparison.conclusive:
        lines += [f"**No concloent:** les dues primeres fitxes estan a {comparison.gap} punts.", ""]
    for c in comparison.top:
        lines.append(f"- **{c.label}** · compatibilitat {c.compat}")
        for kind, findings in (("a favor", c.supports[:3]), ("en contra", c.against[:3])):
            for f in findings:
                lines.append(f"  - {kind}: {f.item if f.item[1:].isdigit() else name(f.item)} "
                             f"(fitxa: {f.expected}) — {f.citation}, p. {f.page}")
    lines += ["", "## Interpretació del patró", "", paragraphs.get("interpretation") or GAP, ""]
    if passages:
        lines += ["## Fonts recuperades", ""] + [f"[{i}] {p.citation}, p. {p.page}" for i, p in enumerate(passages, 1)]
    lines += ["", "## Limitacions", ""] + [f"- {x}" for x in LIMITATIONS]
    if removed:
        lines += ["", f"<details><summary>{len(removed)} frases retirades pel control</summary>", ""]
        lines += [f"- {reason}: «{sentence}»" for sentence, reason in removed] + ["</details>"]
    return "\n".join(lines)
