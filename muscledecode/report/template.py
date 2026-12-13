"""§5–6 Deterministic report in Catalan. The findings summary is written from the grades; the LLM only
writes the interpretation (without it, a gap for the specialist)."""

import re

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


# Latin or English muscle names the LLM copies from the papers, beyond the sheets' ids (longest first)
EXTRA_NAMES = {"biceps femoris": "bíceps femoral", "medial gastrocnemius": "gastrocnemi medial",
               "lateral gastrocnemius": "gastrocnemi lateral", "gastrocnemius": "gastrocnemi",
               "gluteus": "gluti", "tibialis": "tibial", "peroneus": "peroneal"}


def catalan_names(text, sheets):
    """Replace the Latin/English muscle names of the papers with the Catalan names of the sheets."""
    names = {m["id"].replace("_", " "): m["ca"][0].lower() + m["ca"][1:] for m in sheets["muscles"]}
    names.update({k: v for k, v in EXTRA_NAMES.items() if k not in names})
    for latin in sorted(names, key=len, reverse=True):
        text = re.sub(rf"\b{re.escape(latin)}\b", names[latin], text, flags=re.IGNORECASE)
    return text


def summary(results, sheets):
    """«Resum de les troballes» from the grades (worst side), by region: never invented."""
    worst, not_evaluable = {}, set()
    for r in results:
        if r.grade is None:
            not_evaluable.add((r.region, r.muscle))
        else:
            worst[r.region, r.muscle] = max(worst.get((r.region, r.muscle), 0), r.grade)
    name = lambda m: (lambda c: c[0].lower() + c[1:])(muscle_name(m, sheets))  # noqa: E731
    parts = []
    for region in ("pelvis", "thigh", "leg"):
        graded = sorted(((g, m) for (reg, m), g in worst.items() if reg == region), key=lambda x: (-x[0], x[1]))
        if not graded:
            continue
        affected = ", ".join(f"{name(m)} (grau {g})" for g, m in graded if g >= 2) or "cap"
        spared = ", ".join(name(m) for g, m in graded if g <= 1) or "cap"
        parts.append(f"{REGION[region]}: afectats {affected}; conservats {spared}.")
    na = sorted({name(m) for reg, m in not_evaluable if (reg, m) not in worst})
    if na:
        parts.append(f"No avaluables: {', '.join(na)}.")
    return " ".join(parts) or "Cap múscul graduat en aquest estudi."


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
    from muscledecode.report.words import in_words                      # words imports this module
    lines += ["", "## En paraules", ""] + [f"- {w['text']}" for w in in_words(results, signs, comparison, sheets)]
    lines += ["", "## Resum de les troballes", "", paragraphs.get("summary") or GAP, "",
              "## Comparació amb les fitxes de la literatura", ""]
    if not comparison.conclusive:                                           # the verdict, worded once in words.py
        from muscledecode.report.words import confidence
        lines += [f"**{confidence(comparison, sheets)}**", ""]
    for c in comparison.top:
        chance = "" if c.chance is None else f" · a l'atzar {c.chance} · z {c.z}"
        lines.append(f"- **{c.label}** · compatibilitat {c.compat}{chance}")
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
