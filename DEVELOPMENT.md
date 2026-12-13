# Developer guide

Read this first, then [docs/descripcion_tecnica_v2.md](docs/descripcion_tecnica_v2.md) for the method and [docs/DECISIONS.md](docs/DECISIONS.md) for the reasons. Thirty minutes with these three files should be enough to change any block.

## 1. The system in one picture

```
case folder (DICOM)
  │ 1 ingestion        muscledecode/ingestion      → Volume (axial T1 series, geometry)      + SkippedSeries
  │ 2 segmentation     muscledecode/segmentation   → Mask (MuscleMap labels, pediatric scale)
  │ 3 quantification   muscledecode/quantification → MuscleResult per muscle and side (fat %, Mercuri 0–4) + signs S1–S11
  │ 4 comparator       muscledecode/comparator     → Comparison (top 3, compatibility 0–100, findings with citations)
  │ 5 report           muscledecode/report         → Catalan report: deterministic template + LLM paragraphs, checked
  ▼ 6 viewer           muscledecode/ui             → HTTP server on 127.0.0.1 + one-file viewer (visor.html)
```

Every block takes and returns the frozen dataclasses of [`muscledecode/contract.py`](muscledecode/contract.py). Nothing is written to disk between blocks: the whole pipeline lives in memory.

## 2. Where things are

| File | What it does |
|---|---|
| `contract.py` | `Volume`, `Mask`, `MuscleResult`, `Finding`, `Candidate`, `Comparison`. Start here. |
| `labels.py` | MuscleMap wholebody v1.4 label ids → muscle names; odd = left, even = right. |
| `ingestion/reader.py` | Reads only the DICOM tags it needs and groups slices into series. |
| `ingestion/curation.py` | One small rule per reason to skip a series (not axial, not T1, fat-suppressed…). |
| `ingestion/loader.py` | Loads a series sorted by physical position. |
| `segmentation/port.py` | `Segmenter` interface: any model plugs in here. |
| `segmentation/musclemap.py` | MuscleMap adapter (MONAI, GPU if available). |
| `segmentation/pediatric_scale.py` | Shows the child's anatomy to the adult model at a larger pixel size. |
| `quantification/regions.py` | Region of each slice from the bones found; which slices form the single stack. |
| `quantification/fat.py` | Bias correction and fat % per pixel estimated from T1. |
| `quantification/mercuri.py` | Fat per muscle → Mercuri grade 0–4, stability with thresholds ±10 %. |
| `quantification/signs.py` | Signs S1–S11: S1–S3 from the image (experimental), S4–S11 from the grades. |
| `comparator/patrones_musculares.json` | **The disease sheets**: 10 diseases × 28 muscles + 11 signs, each cell with a verbatim citation and page. |
| `comparator/ranking.py` | Agreement per cell, fixed weights, compatibility 0–100; `RankingStrategy` (Strategy pattern) and the default `CompatRanking`: top 3, «no concloent» when the gap < 5 points. |
| `comparator/chance.py` | Optional `ChanceRanking` (`--ranking chance`): order by excess over shuffled grades, verdict «Cap fitxa destaca». |
| `report/template.py` | Deterministic Catalan report and the findings summary; Latin/English → Catalan muscle names. |
| `report/words.py` | «En paraules»: the result in four template sentences (pattern, why the first, confidence, not evaluable). No LLM. |
| `report/library.py`, `retrieve.py` | Passages of the papers and sheets, BM25 search filtered by the top-3 diseases. |
| `report/writer.py` | Local LLM (Ollama, loopback only) writes the interpretation from facts + passages. |
| `report/scientific.py` | Long technical report: one self-contained HTML page that only formats `patient_view` + `report_view`. |
| `report/style.py` | The one palette (and embedded Raleway) shared by both reports; a test checks the viewer uses the same colours. |
| `report/checker.py` | Removes any LLM sentence with an invented citation, a wrong grade or diagnostic wording. |
| `ui/cases.py` | Runs blocks 1–4 for every case in a background thread; builds the viewer stack. |
| `ui/server.py` | stdlib HTTP server, routes, uploads, CLI. |
| `ui/views.py` | JSON/PNG for the viewer. No scoring logic here. |
| `ui/visor.html` | The whole viewer: HTML + CSS + JS in one file, no build step. |
| `validation/evaluate.py` | Is the real disease in the top 3? Outside the clinical flow. |

## 3. HTTP API (ui/server.py)

| Route | Returns |
|---|---|
| `GET /` | `visor.html` |
| `GET /api/estat` | Processing status and the list of series (with `duplicada_de` for repeated series) |
| `GET /api/serie/<key>` | Series geometry; slices and overlays as PNG under the same prefix |
| `GET /api/m/pila/<patient>` | The patient stack: pelvis → thigh → leg, each height once |
| `GET /api/pacient/<patient>` | Grades table, ranking, signs, «En paraules» (`en_paraules`) |
| `POST /api/pacient/<patient>` | Same, after the specialist corrects grades |
| `POST /api/m/informe/<patient>` | Printable report (`en_paraules`, summary, interpretation, sources) |
| `POST /api/m/cientific/<patient>` | Long technical report (HTML) with the same data and LLM text as the printable one |
| `POST /api/m/llm` | Chat answer from the local LLM or the sheets' quotes |
| `POST /api/pujar/<id>/<n>`, `/api/pujar/<id>/fi` | Upload a case folder file by file, then process it |

## 4. Common changes

- **Add or fix a disease pattern:** edit `comparator/patrones_musculares.json` (every cell needs `citation` and `page`). Run `pytest tests/test_comparator.py`.
- **Change a threshold:** Mercuri cut-offs in `quantification/mercuri.py`; affected/spared in `comparator/ranking.py` (`SPARED_MAX`, `AFFECTED_MIN`); «no concloent» gap in `NOT_CONCLUSIVE_GAP`. Write the reason in `docs/DECISIONS.md` first.
- **Another segmentation model:** implement `Segmenter` (`segmentation/port.py`) and pass it to `Cases`.
- **Change a sentence of the result:** `report/words.py` (viewer and report) or `report/template.py` (report only).
- **Viewer UI:** `ui/visor.html`. State lives in the global `S`; `pinta*()` functions redraw one part each. Check the script with `node --check` after extracting it (see below).

## 5. Testing

```powershell
pytest                       # ~30 s, synthetic DICOM from tests/synthetic.py, no MuscleMap needed
```

- `tests/synthetic.py` writes one schematic thigh as DICOM; `tests/test_comparator.textbook_case(disease)` builds results that follow a sheet exactly.
- UI tests start the real server on a free port with a fake segmenter (`tests/test_ui.ThighSegmenter`).
- JS syntax: extract the `<script>` of `visor.html` to a temporary `.js` file and run `node --check` on it.
- Never add a real case, a mask or a screenshot of one as a fixture.

## 6. Conventions

- Code and docs in English; everything the user reads (viewer, report) in Catalan.
- Short modules, pure functions where possible, comments only for the why.
- One branch and one pull request per change; `git add` with explicit paths.
- A design decision goes into `docs/DECISIONS.md` before the code.

## 7. Gotchas

- **Line endings:** the repo stores LF; with `core.autocrlf=true` a whole-file CRLF diff can appear. Normalise to LF before committing.
- **Stations with the same heights:** some scanners move the table per station and give every station the same z. The stack is therefore ordered by region first (pelvis, thigh, leg), then by height (`ui/cases.viewer_stack`).
- **Duplicated series:** a series whose heights are already shown by a series of the same region is marked `duplicada_de` and left out of the stack; it can still be opened alone.
- **Grades are per patient, not per series:** hiding a series with the eye icon changes only what the viewer shows, never the grades or the ranking.
- **The LLM is optional:** every path must work without `--llm` (gaps stay «[A completar per l'especialista]»).
