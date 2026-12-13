"""§5–6 The result in words: short Catalan sentences built from the grades, the signs and the comparator.

Deterministic templates only (no LLM): every muscle, grade and number in a sentence comes from the
results or the sheets. Used by the viewer («En paraules») and by both reports.
"""

from muscledecode.report.template import muscle_name

REGION = {"pelvis": "la pelvis", "thigh": "la cuixa", "leg": "la cama"}
SIGN = {   # how a present sign reads in a sentence
    "S1": "el vast lateral té una vora de greix amb el centre conservat (signe experimental)",
    "S2": "hi ha una ombra central al recte femoral (signe experimental)",
    "S3": "hi ha una vora de greix entre el soli i els gastrocnemis (signe experimental)",
    "S4": "el semitendinós està més afectat que la resta d'isquiotibials",
    "S5": "es conserven el sartori, el gràcil, l'adductor llarg i el semitendinós (signe del trèvol amb fruit)",
    "S6": "el gastrocnemi medial està molt més afectat que el lateral",
    "S7": "el soli està més afectat que els gastrocnemis",
    "S8": "l'adductor major està afectat i l'adductor llarg, conservat",
    "S9": "els vasts estan afectats però el recte femoral es conserva",
    "S10": "el gluti mitjà i el menor estan més afectats que el major",
    "S11": "el sartori està afectat i el gràcil, conservat",
}
AFFECTED, SPARED = 2, 1


def _n(x):
    return f"{x:.1f}".replace(".", ",")


def _the(name):
    """Catalan article + muscle name in lower case: «el sartori», «l'adductor major»."""
    name = name[0].lower() + name[1:]
    return ("l'" if name[0] in "aeiouàèéíòóúh" else "el ") + name


def _of(name):
    """«del sartori», «de l'adductor major»."""
    the = _the(name)
    return "del " + the[3:] if the.startswith("el ") else "de " + the


def _join(items):
    items = list(items)
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " i " + items[-1]


def _short(label):
    return label.split(" (")[0]


def _is_sign(item):
    return item[0] == "S" and item[1:].isdigit()


def _label(sign, sheets):
    return next((s["label_ca"] for s in sheets["signs"] if s["id"] == sign), sign)


def _item(f, sheets):
    """A muscle with its article, or a sign by its name: «el sartori», «el signe «Trèvol amb fruit…»»."""
    if _is_sign(f.item):
        return f"el signe «{_label(f.item, sheets)}»"
    return _the(muscle_name(f.item, sheets))


def pattern(results, signs, sheets):
    """Where the involvement is, what is most affected, what is spared, and the signs that are present."""
    worst, sides = {}, {}
    for r in results:
        if r.grade is not None:
            worst[r.muscle] = max(worst.get(r.muscle, 0), r.grade)
            sides.setdefault(r.muscle, {})[r.side] = r.grade
    if not worst:
        return "Cap múscul graduat: no es pot descriure el patró."
    region = {r.muscle: r.region for r in results}
    mean = {reg: sum(g for m, g in worst.items() if region[m] == reg) / n
            for reg in REGION if (n := sum(region[m] == reg for m in worst))}
    order = sorted(mean, key=lambda reg: -mean[reg])
    asym = [m for m, s in sides.items() if len(s) == 2 and abs(s["R"] - s["L"]) >= 2]
    text = (f"Afectació {'asimètrica' if asym else 'simètrica'} de predomini a {REGION[order[0]]} "
            f"(grau mitjà {_n(mean[order[0]])})")
    text += "; " + ", ".join(f"a {REGION[reg]}, {_n(mean[reg])}" for reg in order[1:]) + "." if len(order) > 1 else "."
    name = lambda m: _the(muscle_name(m, sheets))  # noqa: E731
    hit = sorted((m for m in worst if worst[m] >= AFFECTED), key=lambda m: (-worst[m], m))[:4]
    if hit:
        text += f" Els més afectats són {_join(f'{name(m)} ({worst[m]})' for m in hit)}."
    kept = sorted((m for m in worst if worst[m] <= SPARED and region[m] == order[0]), key=lambda m: (worst[m], m))[:4]
    if kept:
        text += f" A {REGION[order[0]]} es conserven {_join(name(m) for m in kept)}."
    present = [SIGN[s] for s in sorted(signs, key=lambda s: int(s[1:])) if signs.get(s) is True and s in SIGN]
    if present:
        text += " Signes de patró: " + "; ".join(present) + "."
    if asym:
        text += " Diferència entre costats a " + _join(f"{name(m)} (D {sides[m]['R']} / E {sides[m]['L']})" for m in asym) + "."
    return text


def why_first(comparison, sheets):
    """Why the first sheet comes out: the heaviest findings that fit, and the heaviest one against."""
    if not comparison.top:
        return None
    c = comparison.top[0]
    fits = sorted((f for f in c.findings if f.agreement == 1), key=lambda f: -f.weight)[:5]
    against = sorted((f for f in c.findings if f.agreement == 0), key=lambda f: -f.weight)[:2]
    parts = []
    for expected, word in (("affected", "afectat"), ("spared", "conservat")):
        items = [_item(f, sheets) for f in fits if f.expected == expected and not _is_sign(f.item)]
        if items:
            parts.append(f"{_join(items)} {word}{'s' if len(items) > 1 else ''}")
    text = f"El patró s'assembla més al descrit per a {_short(c.label)} (compatibilitat {_n(c.compat)}"
    if c.chance is not None:      # "chance" strategy: what the same grades would give placed at random
        text += f"; amb els mateixos graus repartits a l'atzar s'esperaria {_n(c.chance)}"
    text += ")"
    text += f" perquè hi coincideixen {' i '.join(parts)}." if parts else "."
    signs = [_label(f.item, sheets) for f in fits if _is_sign(f.item) and f.expected == "yes"]
    if signs:
        text += (f" També hi és present el signe «{signs[0]}»." if len(signs) == 1 else
                 f" També hi són presents els signes {_join(f'«{x}»' for x in signs)}.")
    absent = [_label(f.item, sheets) for f in fits if _is_sign(f.item) and f.expected == "no"]
    if absent:
        text += f" Com espera la fitxa, no hi ha {_join(f'«{x}»' for x in absent)}."
    if against:
        def contra(f):
            if f.expected in ("yes", "no"):
                return f"{_item(f, sheets)}: la fitxa l'espera {'present' if f.expected == 'yes' else 'absent'}"
            return (f"{_item(f, sheets)}, que la fitxa descriu {'conservat' if f.expected == 'spared' else 'afectat'}, "
                    f"té grau {f.observed}")
        text += " En contra: " + "; ".join(contra(f) for f in against) + "."
    else:
        text += " Cap troballa important hi va en contra."
    return text


def confidence(comparison, sheets):
    """How far the first is from the second and, if they are close, what tells them apart."""
    if len(comparison.top) < 2:
        return None
    a, b = comparison.top[:2]
    if not comparison.fits:
        return ("Cap fitxa destaca sobre l'atzar: cap compatibilitat supera prou la que donarien els mateixos graus "
                "repartits a l'atzar entre els músculs. Les fitxes es mostren només per transparència.")
    unit = "punts" if comparison.strategy == "compat" else "de z (desviacions per sobre de l'atzar)"
    gap = f"{_n(comparison.gap)} {unit}"
    if comparison.conclusive:
        return f"Diferència clara amb el segon ({_short(b.label)}, {_n(b.compat)}): {gap}."
    fa, fb = {f.item: f for f in a.findings}, {f.item: f for f in b.findings}
    split = [k for k in fa if k in fb and fa[k].expected != fb[k].expected]
    text = f"No concloent: {_short(a.label)} i {_short(b.label)} estan a {gap}"
    if split:
        k = max(split, key=lambda k: fa[k].weight + fb[k].weight)
        what = _item(fa[k], sheets) if _is_sign(k) else f"l'estat {_of(muscle_name(k, sheets))}"
        text += f"; els separa sobretot {what}"
    return text + ". Cal valorar-ho amb la clínica."


def verdict(comparison):
    """'concloent', 'no_concloent' or 'cap_destaca' (the last only with the "chance" strategy)."""
    return "cap_destaca" if not comparison.fits else "concloent" if comparison.conclusive else "no_concloent"


def not_evaluable(results, sheets):
    graded = {r.muscle for r in results if r.grade is not None}
    missing = sorted({muscle_name(r.muscle, sheets) for r in results if r.grade is None and r.muscle not in graded})
    if not missing:
        return None
    count = "1 múscul no s'ha" if len(missing) == 1 else f"{len(missing)} músculs no s'han"
    return (f"{count} pogut graduar ({_join(m[0].lower() + m[1:] for m in missing)}): "
            "no compten ni a favor ni en contra.")


def in_words(results, signs, comparison, sheets):
    """[{'k': 'patro'|'per_que'|'confianca'|'no_avaluables', 'text': ...}], the ones that apply."""
    out = [("patro", pattern(results, signs, sheets)), ("per_que", why_first(comparison, sheets)),
           ("confianca", confidence(comparison, sheets)), ("no_avaluables", not_evaluable(results, sheets))]
    return [{"k": k, "text": t} for k, t in out if t]
