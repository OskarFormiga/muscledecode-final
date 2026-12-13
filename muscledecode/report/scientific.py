"""§5–7 Scientific report of one case: the full record as ONE self-contained HTML page (inline CSS, SVG and font,
no script), printable to A4 from the browser.

Pure formatting of what the viewer already serves (`views.patient_view` and `views.report_view`): it computes no
grade, score or sentence of its own, so it cannot disagree with the viewer or the printable report. Catalan text.
Idea and layout from the team's `scientific-report` branch, rewritten on main's code.
"""

from html import escape

from muscledecode.quantification.mercuri import STABILITY, THRESHOLDS
from muscledecode.report.style import LOGO_ALT, PALETTE, SANS, css_variables, font_face, logo_uri
from muscledecode.segmentation.pediatric_scale import SCALES

TITLE = "Informe tècnic d'anàlisi de ressonància muscular (T1)"
WORD_KEY = {"patro": "Patró", "per_que": "Per què", "confianca": "Confiança", "no_avaluables": "No avaluables"}
EXPECTED = {"affected": "afectat", "spared": "conservat", "variable": "variable", "yes": "present", "no": "absent"}
OBSERVED = {True: "present", False: "absent", None: "–"}
VERDICT = {"concloent": "Concloent", "no_concloent": "No concloent", "cap_destaca": "Cap fitxa destaca sobre l'atzar"}
CSS = """
body{margin:0;background:#e4e5e8;font:10pt/1.5 %(sans)s;color:var(--ink);font-variant-numeric:lining-nums tabular-nums}
main{box-sizing:border-box;width:210mm;margin:16px auto;padding:14mm 16mm;background:#fff}
header{border-top:5px solid var(--acc);padding-top:10px;display:flex;justify-content:space-between;gap:16px}
header h1{font-size:15pt;margin:0;color:var(--acc)}
.vhlogo{display:block;height:10mm;width:auto;margin:0 0 3.5mm} header p{margin:2px 0 0;color:var(--mut);font-size:8.5pt}
.id{border-collapse:collapse;font-size:8.5pt} .id th{text-align:left;font-weight:normal;color:var(--mut);background:var(--bg)}
.id th,.id td{border:1px solid var(--line);padding:2px 8px}
.band{margin:12px 0;padding:6px 10px;background:var(--bg);border-left:4px solid var(--acc);font-size:9pt}
h2{font-size:8.5pt;text-transform:uppercase;letter-spacing:.7px;color:var(--acc);border-bottom:1px solid var(--acc);
  padding-bottom:2px;margin:16px 0 6px}
section{break-inside:avoid-page} p{margin:0 0 5px}
p,.band,.disc,ul li{text-align:justify;hyphens:auto} .refs li{text-align:left}
table.t{border-collapse:collapse;width:100%%;font-size:8.5pt} .t th{text-align:left;background:var(--bg);
  border-bottom:1px solid var(--mut);padding:2px 6px} .t td{border-bottom:1px solid var(--line);padding:2px 6px}
.t td.c,.t th.c{text-align:center} .t tr.rg td{font-weight:bold;color:var(--acc)}
.g{display:inline-block;min-width:22px;text-align:center;border-radius:2px;font-weight:bold}
.g0{background:var(--g0)}.g1{background:var(--g1)}.g2{background:var(--g2)}.g3{background:var(--g3)}
.g4{background:var(--g4);color:#fff}.gna{background:repeating-linear-gradient(45deg,#9a9ea5 0 2px,#d9dbdf 2px 5px)}
.pos{color:#1f6f43}.neg{color:#a33}.mut{color:var(--mut)} figcaption{font-size:8pt;color:var(--mut)}
.verd{display:inline-block;border:1px solid var(--acc);color:var(--acc);border-radius:3px;padding:0 6px;font-weight:bold}
.refs li{font-size:8.5pt;margin-bottom:2px} .disc{border:1px solid var(--line);background:var(--bg);padding:6px 9px;font-size:8pt}
.sign{display:grid;grid-template-columns:1.4fr 1fr 1fr;gap:14px;margin-top:18px;font-size:8pt;color:var(--mut)}
.sign div{border-top:1px solid var(--ink);padding-top:3px;min-height:30px}
@media print{body{background:#fff}main{margin:0;width:auto;padding:0}@page{size:A4;margin:14mm}}
""" % {"sans": SANS}


def _e(x):
    return escape(str(x), quote=True)


def _n(x, digits=1):
    return "–" if x is None else f"{x:.{digits}f}".replace(".", ",")


def _page(page):
    return f", p. {page}" if page else ""


def _grade(cell):
    if not cell:
        return '<span class="mut">–</span>'
    g = cell["grau"]
    mark = "*" if cell.get("corregit") else ""
    return f'<span class="g {"gna" if g == "NA" else f"g{g}"}">{g}{mark}</span>'


def _ranking_svg(candidates):
    """Horizontal bars: compat of every sheet, with the chance level as a tick when the strategy gives one."""
    row, width, left = 18, 440, 150
    out = []
    for i, c in enumerate(candidates):
        y, w = i * row + 4, (c["compat"] or 0) / 100 * (width - left - 40)
        out.append(f'<text x="0" y="{y + 11}" font-size="9">{_e(c["nom"].split(" (")[0])}</text>'
                   f'<rect x="{left}" y="{y + 2}" width="{w:.1f}" height="11" fill="{PALETTE["acc" if i == 0 else "line"]}"/>'
                   f'<text x="{left + w + 4:.1f}" y="{y + 11}" font-size="9">{_n(c["compat"])}</text>')
        if c.get("atzar") is not None:
            x = left + c["atzar"] / 100 * (width - left - 40)
            out.append(f'<line x1="{x:.1f}" x2="{x:.1f}" y1="{y}" y2="{y + 15}" stroke="{PALETTE["ink"]}" stroke-width="1.5"/>')
    height = len(candidates) * row + 6
    return (f'<svg viewBox="0 0 {width} {height}" width="100%" role="img" aria-label="Compatibilitat per fitxa" '
            f'style="font-family:{_e(SANS)}">{"".join(out)}</svg>')


def _contributions(c, label):
    """Points each compared cell adds to the first sheet's compat, or takes away from it (they add up to it)."""
    items = c["musc"] + c["signes"]
    total = sum(x["w"] for x in items) or 1
    rows = sorted(items, key=lambda x: -x["w"])
    body = "".join(
        f'<tr><td>{_e(label(x))}</td><td>{EXPECTED.get(x["esperat"], _e(x["esperat"]))}</td>'
        f'<td class="c">{_e(x["grau"]) if "grau" in x else OBSERVED.get(x.get("observat"), "–")}</td>'
        f'<td class="c pos">{"+" + _n(100 * x["w"] * x["acord"] / total) if x["acord"] > 0 else ""}</td>'
        f'<td class="c neg">{"−" + _n(100 * x["w"] * (1 - x["acord"]) / total) if x["acord"] < 1 else ""}</td>'
        f'<td class="mut">{_e(x["ref"])}{_page(x.get("pag"))}</td></tr>' for x in rows)
    return ('<table class="t"><thead><tr><th>Element</th><th>Fitxa</th><th class="c">Pacient</th><th class="c">Suma</th>'
            f'<th class="c">Perd</th><th>Font</th></tr></thead><tbody>{body}</tbody></table>')


def render(view, report, meta):
    """The page. `view`: patient_view; `report`: report_view; `meta`: {'pacient', 'data', 'model', 'versio'}."""
    names = {r["id"]: r["nom"] for r in view["taula"]}
    signs = {k: v["nom"] for k, v in view["signes"].items()}
    label = lambda x: names.get(x.get("m"), signs.get(x.get("s"), x.get("m") or x.get("s")))  # noqa: E731
    first = view["top"][0] if view["top"] else None
    verdict = VERDICT.get(view.get("veredicte"), "")
    removed = report["retirades"]
    corrected = any(c.get("corregit") for r in view["taula"] for c in (r.get("D"), r.get("E")) if c)

    rows, region = [], None
    for r in view["taula"]:
        if r["regio"] != region:
            region = r["regio"]
            rows.append(f'<tr class="rg"><td colspan="5">{_e(region)}</td></tr>')
        pct = lambda c: f'{c["pct"]} %' if c and c.get("pct") is not None else "–"  # noqa: E731
        rows.append(f'<tr><td>{_e(r["nom"])}</td><td class="c">{_grade(r.get("D"))}</td><td class="c">{_grade(r.get("E"))}'
                    f'</td><td class="c">{pct(r.get("D"))}</td><td class="c">{pct(r.get("E"))}</td></tr>')

    refs = sorted({(x["ref"], x.get("pag")) for c in view["top"] for x in c["musc"] + c["signes"]}, key=str)
    refs += [(s["ref"], s["pag"]) for s in report["fonts"] if (s["ref"], s["pag"]) not in refs]
    strategy = ("per excés sobre l'atzar (mateixos graus barrejats 500 vegades entre els músculs)"
                if view.get("estrategia") == "chance" else "per compatibilitat")

    parts = [
        f'<header><div><img class="vhlogo" src="{logo_uri()}" alt="{_e(LOGO_ALT)}"><h1>{TITLE}</h1>'
        f'<p>MuscleDecode · eina de suport a l\'especialista · no és un diagnòstic</p></div>'
        f'<table class="id"><tr><th>Pacient</th><td>{_e(meta["pacient"])}</td></tr><tr><th>Data</th><td>{_e(meta["data"])}'
        f'</td></tr><tr><th>Segmentació</th><td>{_e(meta["model"])}</td></tr><tr><th>Versió</th><td>{_e(meta["versio"])}'
        '</td></tr></table></header>',
        '<div class="band">Prediagnòstic orientatiu generat automàticament a partir de la RM ponderada en T1. '
        "L'ha de revisar i validar un especialista.</div>",
        '<section><h2>Resum</h2>' + "".join(f'<p><b>{WORD_KEY.get(w["k"], w["k"])}.</b> {_e(w["text"])}</p>'
                                            for w in view["en_paraules"]) + "</section>",
        '<section><h2>1. Dades i mètode</h2><p>Sèries axials T1 de pelvis i extremitats inferiors. Segmentació automàtica '
        f'amb {_e(meta["model"])}, provant escales pediàtriques {", ".join(_n(s, 2) for s in SCALES)}. Greix estimat per '
        "la intensitat T1 després de corregir la inhomogeneïtat (N4); no és una fracció de greix mesurada (Dixon). "
        f'Grau de Mercuri 0–4 amb llindars {", ".join(f"{t:.0%}" for t in THRESHOLDS)} de greix; un grau és estable si '
        f'no canvia movent els llindars ±{STABILITY:.0%}. Comparació amb {len(view["totes"])} fitxes publicades, '
        f'ordenades {strategy}.</p></section>',
        '<section><h2>2. Resultats</h2><table class="t"><thead><tr><th>Múscul</th><th class="c">D</th><th class="c">E</th>'
        f'<th class="c">Greix D</th><th class="c">Greix E</th></tr></thead><tbody>{"".join(rows)}</tbody></table>'
        f'<figcaption>Grau de Mercuri per costat; NA: no avaluable.{" * corregit per l&#39;especialista." if corrected else ""}'
        f'</figcaption><p><b>Afectats:</b> {_e(report["afectats"])}. <b>Conservats:</b> {_e(report["conservats"])}. '
        f'<b>No avaluables:</b> {_e(report["no_avaluables"])}.</p></section>',
        f'<section><h2>3. Comparació amb la literatura</h2><p>Veredicte: <span class="verd">{verdict}</span> · '
        f'diferència amb el segon {_n(view["gap"], 2)} {"de z" if view.get("estrategia") == "chance" else "punts"}.</p>'
        f'<figure>{_ranking_svg(view["totes"])}<figcaption>Compatibilitat 0–100 amb cada fitxa (no és una probabilitat).'
        f'{" La marca vertical és el nivell esperat a l&#39;atzar." if view.get("estrategia") == "chance" else ""}'
        '</figcaption></figure>'
        + (f'<p>Per què surt <b>{_e(first["nom"])}</b>: punts que suma o perd cada element comparat.</p>'
           + _contributions(first, label) if first else "") + "</section>",
        f'<section><h2>4. Interpretació</h2><p>{_e(report["interpretacio"])}</p>'
        + (f'<p class="mut">{removed} frases retirades pel verificador.</p>' if removed else "") + "</section>",
        '<section><h2>5. Limitacions</h2><ul>' + "".join(f"<li>{_e(x)}</li>" for x in report["limitacions"])
        + "</ul></section>",
        '<section><h2>6. Revisió de l\'especialista</h2><div class="sign"><div>Nom i signatura</div><div>Data</div>'
        '<div>Validat / modificat</div></div></section>',
        '<section><h2>Referències</h2><ol class="refs">' + "".join(
            f'<li>{_e(r)}{_page(p)}</li>' for r, p in refs) + "</ol></section>",
        '<p class="disc">Eina de recerca. No és un dispositiu mèdic ni substitueix el criteri clínic. '
        "Tot el càlcul s'ha fet en local.</p>",
    ]
    return (f'<!DOCTYPE html><html lang="ca"><head><meta charset="utf-8"><title>{TITLE} · {_e(meta["pacient"])}</title>'
            f'<style>{font_face()}{css_variables()}{CSS}</style></head><body><main>{"".join(parts)}</main></body></html>')
