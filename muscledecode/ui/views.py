"""§6 JSON and PNG the viewer asks for, built from the outputs of blocks 1–5. No scoring logic lives here."""

import time
from dataclasses import replace
from importlib.metadata import version

import numpy as np

from muscledecode import labels
from muscledecode.comparator import compare, rank
from muscledecode.comparator.ranking import agree_muscle
from muscledecode.contract import MuscleResult
from muscledecode.quantification import NO_FAT_REFERENCE, regions, worst_by_muscle
from muscledecode.quantification.signs import grade_signs
from muscledecode.report import answer, write
from muscledecode.report import scientific
from muscledecode.report.template import GAP, LIMITATIONS, listed
from muscledecode.report.words import in_words, verdict
from muscledecode.ui import png

SIDE = {"R": "D", "L": "E"}
REGION = {"pelvis": "pelvis", "thigh": "cuixa", "leg": "cama", None: "altra"}
REGION_LABEL = {"pelvis": "Pelvis", "thigh": "Cuixa", "leg": "Cama"}
BONE_CA = {"ilium": "Ili", "sacrum": "Sacre", "femur": "Fèmur", "patella": "Ròtula", "tibia": "Tíbia", "fibula": "Peroné"}
IMAGE_SIGNS = {"S1", "S2", "S3"}
CORRECTED_NA = "corrected to not evaluable by the specialist"
NOTE = {regions.NOT_FOUND: "No trobat per la segmentació: possible substitució greixosa",
        NO_FAT_REFERENCE: "Sense referència de greix a la sèrie", CORRECTED_NA: "Corregit pel metge"}


def _name(muscle, sheets):
    catalan = {m["id"]: m["ca"] for m in sheets["muscles"]}
    return catalan.get(muscle) or BONE_CA.get(muscle) or muscle.replace("_", " ")


# ---------- status and series ----------

def status(cases):
    def row(s):
        z = regions.slice_z_mm(s.volume) if s.volume is not None else [0]
        alerts = sum(r.not_evaluable == regions.NOT_FOUND for r in cases.patients[s.patient].results or [])
        return {"key": s.key, "pacient": s.patient, "nom": s.description, "desc": s.description, "estat": s.status,
                "motiu": s.reason, "error": s.reason, "n": len(z), "z_min": round(float(min(z))), "z_max": round(float(max(z))),
                "pixel_mm": s.volume.spacing_mm[0] if s.volume is not None else None,
                "alertes": alerts if s.status == "fet" else 0, "segons": s.seconds,
                "nomes_visualitzacio": cases.patients[s.patient].view_only, "etiqueta": cases.patients[s.patient].label,
                "duplicada_de": s.duplicate_of}
    return {"model": cases.segmenter.name, "acabat": cases.finished, "actual": cases.current, "registre": cases.log,
            "series": [row(s) for p in cases.patients.values() for s in p.series]}


def _missing(slice_regions, present):
    """Expected muscles not found in one slice: [(muscle, side)]."""
    return [(m, side) for side, region in slice_regions.items() if region in regions.EXPECTED
            for m in regions.EXPECTED[region] if (m, side) not in present]


def series(s, patient, sheets):
    lab = s.mask.labels
    slices = []
    for z, slice_regions in enumerate(s.regions):
        present = {(labels.name(int(v)), labels.side(int(v))) for v in np.unique(lab[z]) if v}
        slices.append({"regio": {SIDE[k]: REGION[v] for k, v in slice_regions.items()},
                       "falten": [{"base": m, "costat": SIDE[side], "nom": _name(m, sheets)}
                                  for m, side in _missing(slice_regions, present)]})
    alerts = []
    for r in patient.results or []:
        zs = [z for z, sr in enumerate(s.regions) if sr[r.side] == r.region]
        if r.not_evaluable == regions.NOT_FOUND and zs:
            alerts.append({"base": r.muscle, "costat": SIDE[r.side], "regio": REGION[r.region], "nom": _name(r.muscle, sheets),
                           "talls_absent": len(zs), "talls_mig": len(zs), "z_ref": zs[len(zs) // 2]})
    return {"key": s.key, "pacient": s.patient, "nom": s.description, "desc": s.description,
            "forma": list(lab.shape), "pixel_mm": s.volume.spacing_mm[0], "gruix_mm": s.volume.spacing_mm[2],
            "z_mm": [float(z) for z in regions.slice_z_mm(s.volume)], "escala": s.mask.scale, "model": s.mask.model,
            "etiquetes": [{"valor": i, "base": labels.name(v), "nom": _name(labels.name(v), sheets),
                           "costat": SIDE.get(labels.side(v), ""), "os": v in labels.BONES}
                          for i, v in enumerate(s.label_values, 1)],
            "talls": slices, "alertes": alerts}


def stack(patient):
    return {"talls": [{"k": k, "z": z, "z_mm": z_mm} for k, z, z_mm in patient.stack]}


# ---------- images ----------

def slice_png(s, z):
    """Grey T1 slice, window p0.5–p99.5 of the series."""
    lo, hi = np.percentile(s.volume.data, [0.5, 99.5])
    return png.encode(np.clip((s.volume.data[z] - lo) / max(hi - lo, 1e-6) * 255, 0, 255))


def layer_png(s, z):
    """R = label index (etiquetes), G = thigh compartment 1–3, B = fat 1–255 on muscle pixels, A = 255."""
    lab = s.mask.labels[z].astype(np.int32)
    index, compartment = np.zeros(lab.max() + 1, np.uint8), np.zeros(lab.max() + 1, np.uint8)
    for i, v in enumerate(s.label_values, 1):
        if v <= lab.max():
            index[v] = i
            compartment[v] = labels.COMPARTMENT.get(labels.name(v), 0)
    rgba = np.zeros(lab.shape + (4,), np.uint8)
    rgba[..., 0], rgba[..., 1], rgba[..., 3] = index[lab], compartment[lab], 255
    if s.fat is not None:
        muscle = (index[lab] > 0) & ~np.isin(lab, list(labels.BONES))
        rgba[..., 2] = np.where(muscle, 1 + np.round(s.fat[z] * 254), 0)
    return png.encode(rgba)


# ---------- patient: table, signs, comparator ----------

def apply_corrections(results, corrections, sheets):
    """Specialist's grades (§7): {muscle: {'D'|'E': 0–4 or 'NA'}} → (results, {(muscle, side): grade})."""
    allowed = {m["id"]: m["region"] for m in sheets["muscles"]}
    fixed = {}
    for muscle, sides in (corrections or {}).items():
        for side_ca, grade in sides.items():
            side = {"D": "R", "E": "L"}.get(side_ca)
            grade = None if grade == "NA" else int(grade)
            if muscle not in allowed or side is None or (grade is not None and not 0 <= grade <= 4):
                raise ValueError(f"invalid correction {muscle} {side_ca} {grade}")
            fixed[muscle, side] = grade
    out = [replace(r, grade=fixed[r.muscle, r.side], fat_pct=None, stable=None,
                   not_evaluable=None if fixed[r.muscle, r.side] is not None else CORRECTED_NA)
           if (r.muscle, r.side) in fixed else r for r in results]
    known = {(r.muscle, r.side) for r in results}
    out += [MuscleResult(m, s, allowed[m], None, g, None, None if g is not None else CORRECTED_NA)
            for (m, s), g in fixed.items() if (m, s) not in known]
    return out, fixed


def evaluate(patient, corrections, sheets):
    """(results, signs, comparison) with the specialist's corrections, recomputed by blocks 3–4."""
    if not corrections:
        return patient.results, patient.signs, patient.comparison, {}
    results, fixed = apply_corrections(patient.results, corrections, sheets)
    signs = {**patient.signs, **grade_signs(worst_by_muscle(results))}
    return results, signs, compare(results, signs, sheets), fixed


def _na_slice(patient, r):
    """Middle slice of the stack in the muscle's region and side, for "click: see the slice"."""
    cases = [(k, z) for k, z, _ in patient.stack
             if next(s for s in patient.series if s.key == k).regions[z][r.side] == r.region]
    return cases[len(cases) // 2] if cases else (None, None)


def _cell(r, patient):
    if r.grade is None:
        k, z = _na_slice(patient, r)
        return {"grau": "NA", "nota": NOTE.get(r.not_evaluable, r.not_evaluable), "key": k, "z": z}
    cell = {"grau": r.grade}
    if r.series is not None:
        cell.update(key=patient.done()[r.series].key, z=r.slice)
    if r.fat_pct is not None:                                 # not after a correction
        cell.update(pct=round(r.fat_pct), estable=r.stable, area_mm2=r.area_mm2)
    return cell


def _candidate(c, results, signs, sheets):
    cell = {(x["disease"], x["muscle"]): x for x in sheets["cells"]}
    sign_ids = {s["id"] for s in sheets["signs"]}
    muscles = [{"m": f.item, "esperat": f.expected, "grau": f.observed, "acord": f.agreement, "w": f.weight,
                "pes": cell[c.disease, f.item]["weight"], "ref": f.citation, "pag": f.page}
               for f in c.findings if f.item not in sign_ids]
    found = [{"s": f.item, "esperat": f.expected, "observat": f.observed, "acord": f.agreement, "w": f.weight,
              "ref": f.citation, "pag": f.page} for f in c.findings if f.item in sign_ids]
    graded = {f.item for f in c.findings}
    not_evaluable = {r.muscle for r in results if r.not_evaluable}
    left_out = [{"k": x["muscle"], "motiu": "no avaluable" if x["muscle"] in not_evaluable else "sense segmentar"}
                for x in sheets["cells"] if x["disease"] == c.disease and x["weight"] and x["status"]
                and x["muscle"] not in graded]
    left_out += [{"k": x["sign"], "motiu": "signe no calculable", "s": True} for x in sheets["sign_cells"]
                 if x["disease"] == c.disease and x["value"] in ("yes", "no", "variable") and signs.get(x["sign"]) is None]
    has_case = next(d.get("has_case", True) for d in sheets["diseases"] if d["id"] == c.disease)
    return {"id": c.disease, "nom": c.label, "te_cas": has_case, "compat": c.compat, "n": len(muscles),
            "musc": muscles, "signes": found, "fora": left_out, "atzar": c.chance, "z": c.z}


def patient_view(patient, sheets, corrections=None):
    if patient.view_only:
        return {"pacient": patient.id, "nomes_visualitzacio": patient.view_only}
    results, signs, comparison, fixed = evaluate(patient, corrections, sheets)
    model = {(r.muscle, r.side): r for r in patient.results}
    by = {(r.muscle, r.side): r for r in results}
    table = []
    for m in sheets["muscles"]:
        row = {"id": m["id"], "nom": m["ca"], "regio": REGION_LABEL.get(m["region"], m["region"])}
        for side in ("R", "L"):
            if (m["id"], side) in by:
                row[SIDE[side]] = _cell(by[m["id"], side], patient)
                if (m["id"], side) in fixed:
                    original = model.get((m["id"], side))
                    row[SIDE[side]].update(corregit=True, grau_model="NA" if original is None or original.grade is None
                                           else original.grade)
        if "D" in row or "E" in row:
            table.append(row)
    sign_label = {s["id"]: s["label_ca"] for s in sheets["signs"]}
    everyone = [_candidate(c, results, signs, sheets) for c in rank(results, signs, sheets)]
    return {"pacient": patient.id, "taula": table,
            "comparador": {r["id"]: {"R": r.get("D", {}).get("grau", "NA"), "L": r.get("E", {}).get("grau", "NA")}
                           for r in table},
            "signes": {s: {"valor": v, "nom": sign_label.get(s, s), "imatge": s in IMAGE_SIGNS} for s, v in signs.items()},
            "totes": everyone, "top": everyone[:len(comparison.top)], "gap": comparison.gap,
            "concloent": comparison.conclusive, "recalculat": bool(fixed), "veredicte": verdict(comparison),
            "encaixa": comparison.fits, "estrategia": comparison.strategy, "z_cal": comparison.z_needed,
            "en_paraules": in_words(results, signs, comparison, sheets),
            "regla_acord": {st: [agree_muscle(st, g) for g in range(5)] for st in ("spared", "affected")}}


# ---------- block 5: printable report and chat ----------

def _sources(passages):
    return [{"ref": p.citation, "pag": p.page, "malaltia": p.disease, "quote": " ".join(p.text.split()[:40]) + "…"}
            for p in passages]


def report_view(patient, corrections, sheets, library, llm):
    results, signs, comparison, _ = evaluate(patient, corrections, sheets)
    paragraphs, passages, removed = write(results, signs, comparison, library, llm, sheets)
    groups = listed(results, sheets)
    return {"afectats": groups["affected"], "conservats": groups["spared"], "no_avaluables": groups["not_evaluable"],
            "resum": paragraphs.get("summary") or GAP, "interpretacio": paragraphs.get("interpretation") or GAP,
            "fonts": _sources(passages), "retirades": len(removed), "limitacions": list(LIMITATIONS),
            "en_paraules": in_words(results, signs, comparison, sheets), "veredicte": verdict(comparison)}


def scientific_view(patient, corrections, sheets, report):
    """The scientific report (HTML) of one case: formats patient_view and the printable report, computes nothing."""
    view = patient_view(patient, sheets, corrections)
    model = next((s.mask.model for s in patient.series if s.mask is not None), "MuscleMap")
    meta = {"pacient": patient.label, "data": time.strftime("%d/%m/%Y %H:%M"), "model": model,
            "versio": f"MuscleDecode {version('muscledecode')} · rànquing {view['estrategia']}"}
    return scientific.render(view, report, meta).encode("utf-8")


def chat_view(patient, corrections, question, sheets, library, llm):
    results, signs, comparison, _ = evaluate(patient, corrections, sheets)
    text, passages = answer(question, results, signs, comparison, library, llm, sheets)
    return {"resposta": text or "No hi ha cap frase que hagi superat el control de cites i graus.",
            "fonts": _sources(passages)}
