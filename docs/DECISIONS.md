# Decisions per block

One entry per block, **before** its code: what A and B do, the evidence, what we keep and why.

## Block 1 · Ingestion (§1)

**Base:** A's ingestion (`ingesta.py`), rewritten and cut from 661 to ~190 lines in `muscledecode/ingestion/` (reader, curation, loader).

**Kept from A:** tag whitelist, grouping by SeriesInstanceUID, sorting by ImagePositionPatient, orientation / slice count / fat-suppression filters, geometric duplicates.

**Changed:**
- Everything in memory: returns a `Volume` (`contract.py`) instead of writing NIfTI to a temp folder.
- Depends only on SimpleITK (no pydicom).
- Fat-suppressed series (TIRM/STIR) are **skipped**: the reference uses T1. A let them through flagged as not gradable.

**Removed (not in the reference, not in our data):** multiframe / Enhanced DICOM, content-based duplicates, splitting series with gaps (a warning remains), geometry warnings.

**From B:** nothing in this block. Its exclusions were hard-coded for two specific patients. The single stack per patient and the thorax/foot exclusion need the region found by segmentation, so they move to block 3.

**Thresholds (technical decision, not calibrated):** axial if |normal·z| ≥ 0.8; at least 5 slices; duplicate if z overlap ≥ 80 % with the same FrameOfReference; fat-suppressed if the name says so or TI is 80–300 ms.

**Check:** 5 tests on the single synthetic case (`tests/synthetic.py`). Locally, on the real cases: 9 cases read in ≤ 1.1 s each; the DMD case has no series left (TIRM only); one duplicate skipped; no gap warnings.

## Block 2 · Segmentation (§2)

**Base:** new code. Neither version matched §2 as written.

| §2 | A (`segmentacion.py`, 539 lines) | B (`MuscleMapEnMemoria`) | Here |
|---|---|---|---|
| In memory | no: `mm_segment` subprocess, NIfTI on disk | yes | yes (from B) |
| Isolated module | no | no | `Segmenter` port + adapter |
| Scale: 5 slices × 1.25–2.4, most muscle, one pass | close (also ×1, ×3, ×3.6, early stop, tie rule) | no: best scale per slice | exactly §2.1 |
| Mask on the original grid | yes | yes | yes |

**From B:** the in-process MONAI pipeline and background removal before normalisation. Device: CUDA if available, else CPU.

**Removed:** A's VRAM monitor, timeouts, GPU→CPU retry, environment overrides, extra factors, Dice between scales, symmetry warnings. B's file mode, regional models and chunking on out-of-memory. Wrong-side and out-of-region label removal move to block 3 (regions) and §4.2 (whitelist).

**Labels:** `labels.py` only says which MuscleMap numbers are lower-limb muscles and which are bones. Names come in block 3.

**Check:** one test with the synthetic case and a fake segmenter (scale choice and grid). The real model on one real case, locally on CPU: scale ×2.0 chosen, 68 lower-limb muscle labels (L+R), mask on the same grid, 11 min (no GPU on this PC; the demo runs on an RTX 4060).

## Block 3 · Quantification (§3)

**Base:** B (viewer + `analisi.py`), the only version that follows §3.2: N4, subcutaneous fat = 100 %, muscle p10 = 0 %, central half of slices, Mercuri 10/30/60/90, ±10 % stability. Rewritten out of the UI code into `muscledecode/quantification/`.

| §3 | A (`mapa_grasa.py`) | B | Here |
|---|---|---|---|
| Region from bones, per slice and side | partial | yes | `regions.slice_region` |
| "No avaluable" when an expected muscle is missing | by size | yes | `regions.missing_expected` |
| Single stack, no thorax/foot | no | yes | `regions.single_stack` (slices with no lower-limb bone are dropped) |
| N4 | no | yes | `fat.n4_correct` |
| References subcutaneous / p10 | no (`min(p10, fat/2.5)`) | yes | `fat.fat_map` |
| Erode + central half of slices | erodes, whole muscle | yes | `mercuri.muscle_fat` |
| Mercuri 10/30/60/90 + ±10 % | 10/30/50/75, no stability | yes | `mercuri.grade`, `mercuri.is_stable` |
| S4–S11 | yes, closer to the sheet wording | yes | A's rules in `signs.grade_signs` |
| S1–S3 border vs centre | yes | yes | B's measure in `signs` |

**Removed:** A's septal fat, proximal–distal gradient, global severity, PNG figures, scale confidence. B's "support layer" (compartments, bright unlabelled signal), compartment grade for NA muscles, colours, and exclusions hard-coded for specific patients.

**Simplification:** B marked NA a muscle missing in ≥ 75 % of the central slices *and* never measured; since a measured muscle always won, this is the same as "expected in a region covered by ≥ 3 slices and never found".

**Signs use the most affected side** of each muscle, as the comparator does (§4.3).

**Shared helper:** `imaging.body_mask` (body vs background) is now used by both the MuscleMap adapter and the subcutaneous ring.

**Check:** 8 tests (synthetic thigh: healthy muscle grade 0, 50 % infiltrated sector grade 2, femur → thigh, missing rectus femoris → not evaluable). One real case locally: 68 muscle-side results (pelvis 17, thigh 30, leg 21), grades 0:47 · 1:18 · 2:3, 8 unstable at ±10 %, no NA, quantification 6.6 s after segmentation.

**Caveat:** these choices were made after seeing A's 2/8 top-3 result. Any improvement is not a blind validation.

## Block 4 · Comparator (§4)

**Base:** A (`comparador.py`, tested, with citations). B's `compara` was a copy of the same formula.

**Score (unchanged):** for each disease, every sheet cell vs the patient's most affected side: fits 1, partly 0.5, against 0; weight = sheet weight × (0.5 + discriminativeness); signs weigh 3; "variable" cells count 0.5. Compatibility 0–100, not a probability.

**From B:** "no concloent" when the first two are less than 5 points apart (A used a 3-point "indistinguishable" list).

**Removed (not in §4):** A's "none fits" (compat < 80 or < 6 cells), P1–P7 report patterns, asymmetry warnings, decisions echoed in the output. B's ±10 % sensitivity inside the LOO (stability is already reported per muscle in block 3).

**Sheets:** our `patrones_musculares.json` (v1.2). It differs from A's only in `maps_to_report_pattern` of S9, which no comparator reads: it only names the pattern in the report (block 5).

**Validation:** `validation/evaluate.py`, outside the package: one folder per diagnosis, prints the position of the real disease. Run instructions in `docs/RUN.md`.

**Check:** 2 tests. A textbook profile of each of the 10 sheets ranks its own disease first; without signs, 5 of the 10 are "no concloent" (col6, dmd, ryr1, sma, tpm3 within 5 points of the 2nd).

## Block 5 · Report with local RAG (§5)

**Base:** new code. A's `informe_llm.py` (957 lines) was the only report, but it retrieved only from the sheets (no papers, no BM25). B had no server-side report.

**From A:** the idea of a deterministic Catalan template with gaps for the specialist, and the Ollama client restricted to loopback with no proxies.

**New, as in §5:**
- `report/library.py`: the 54 local papers cut into ~120-word passages (article + page + disease folder) plus the verified quotes of the sheets, indexed with our own BM25 (~25 lines, no dependency). Literature only.
- `report/retrieve.py`: query from affected / spared / not evaluable muscles and the top-3 diseases; ~12 passages shared among those diseases and the general papers.
- `report/writer.py`: the LLM writes only two paragraphs (summary without literature; interpretation with [n] citations).
- `report/checker.py`: sentence by sentence, removed if it cites a passage not given, gives a muscle a grade different from the table, or uses diagnostic wording. A removed the whole paragraph instead.

**Removed from A (not in §5):** loose-number check, language check, disease aliases, off-table disease list, retries with feedback, P1–P7 section.

**CLI:** `python -m muscledecode <case> --musclemap ... --papers ... [--llm]` prints the report (`docs/RUN.md`).

**Check:** 3 tests (BM25 picks the right passage; checker removes an invented citation, a wrong grade and a diagnosis; report with a fake LLM and without LLM). Locally: the 54 papers give 3,335 passages in 25 s; for textbook LAMA2 and TK2 profiles the first passages come from their own papers (Tan et al., Domínguez-González et al.). The real LLM is tested on the GPU PC (no Ollama here).

## Report fixes after the demo rehearsal

- **«Resum de les troballes» is built from the grades, not by the LLM.** On one case the LLM wrote that no muscles were assessed, which was false. The summary lists, per region, the affected muscles with their worst grade, the spared ones and the not evaluable ones. The LLM now writes only the interpretation, with passages.
- **Checker:** a sentence saying no muscles were assessed is removed when the table has grades.
- **Catalan names:** the LLM copied Latin names from the papers (gluteus, biceps femoris). The prompt asks for the Catalan names, and the output is mapped to them (`template.catalan_names`) before the checker.
- **No glossaries as passages:** pages of abbreviations («VL, vastus lateralis; VM, …»), tables of codes and all-caps titles are left out of the library (`library.is_noise`): about 3 % of the paper passages.

## Block 6 · Interface (§6–7)

**Base:** B's latest viewer (`visor.html`, Catalan), served by a new stdlib server. B's server (`musclemap_visor.py`) was not reused: it recomputed everything with its own analysis code.

**Server (`muscledecode/ui/`):** `cases.py` runs every case through blocks 1–4 in a background thread and keeps the result in memory; `views.py` turns the outputs into the JSON and PNG the viewer asks for; `server.py` answers on 127.0.0.1 only (Host checked, no port sharing, no request log, nothing written to disk); `png.py` is a 20-line PNG encoder (no imaging dependency).

**One logic, in Python:** the viewer had its own copy of the comparator and of the grade signs, used when the doctor corrects a grade (and it already differed: it ignored "variable" signs). Corrections are now sent to the server (`POST /api/pacient/<id>`), which recomputes signs S4–S11 and the ranking with blocks 3–4 and returns the full breakdown that the viewer draws.

**Block 5 in the viewer:** the chat calls `/api/m/llm` (retrieval with the question + local LLM + sentence check). The printable report takes its lists, written paragraphs and limitations from `/api/m/informe` (block 5 text, cached per case and corrections).

**Removed from the viewer (290 → 171 KB):** demo mode with an invented patient; the embedded copy of the sheets (served by `/api/m/fitxes`); the JS comparator; layers the pipeline does not compute (high signal without label, subcutaneous thickness, % unlabelled, scale per region, compartment fat). The thigh compartments stay, from a muscle → compartment table in `labels.py` (§3.1).

**Demo detail:** case folders are named after the disease; the viewer shows «Cas 01…» so the answer is not on screen.

**Small changes in blocks 3–5:** `fat_maps` is public so the viewer shows the same map that was graded; `Candidate.findings` keeps every finding that counted; the report is split into `write` (paragraphs) and `render` (Markdown), and `answer` serves the chat.

**Check:** 1 test on the synthetic case (status without folder names, table, a correction recomputed by the server, a PNG layer, report without LLM). In the browser with two synthetic cases: image and fat panes, prediagnostic, correction, printable report and chat fallback, no console errors.

## Viewer: cases with no T1 are "view only"

A case whose only axial series are fat-suppressed (TIRM/STIR) used to disappear: curation excludes them, because fat cannot be graded on them. Now, only when a case has no T1 at all, those series are loaded (`ingestion.ingest_view_only`), segmented with MuscleMap and shown with a banner: no grades, no fat map, no ranking, no report, no chat. Validation still uses `ingest` and keeps these cases out.

## Fixes after the 8 GB GPU run (report in PR 7)

**Install:** `pip install -e .` failed because setuptools found two top-level packages (`muscledecode`, `validation`). Only `muscledecode` is installed now; `validation/` and `tests/` run from the repo root.

**Block 2, memory:** MuscleMap's post-processing resampled the probabilities of every class back to the original grid at once, which does not fit in an 8 GB GPU (and took ~20 GB of RAM on the CPU for a large case). `grouped_argmax` resamples 8 classes at a time (`CLASS_GROUP`) and keeps the running maximum and its class. The labels are the same: each class is resampled on its own, and ties keep the lowest class, like `argmax`.

**Check:** 1 test with MONAI's own `Invertd` on a flipped, resampled synthetic map of 19 classes with ties: same labels as inverting all classes at once (the test fails if ties are resolved the other way).

## Viewer: patient stack, each height once

Some studies repeat the same region with another field of view (different frame of reference, so curation keeps both). The patient stack interleaved them by height and scrolling jumped between series at every slice. `ui.cases.viewer_stack` shows each height once, from the series with the widest field of view. Display only: quantification is unchanged.

## Viewer: case names and uploading a case

- `--names` shows each case's folder name instead of «Cas 01». It is off by default: the folders are named after the disease, so on screen the name gives away the answer next to the ranking. URLs and ids stay «Cas NN».
- The **+** button uploads a DICOM folder from the browser: one POST per file to `/api/pujar/<id>/<n>`, then `/api/pujar/<id>/fi` with the name. The server writes the files to a temporary folder, reads them with the same ingestion and deletes the folder; the case then goes through blocks 2–4 like the others. Still 127.0.0.1 only.

## Explainability, stack order and duplicated series (13 Dec)

- **«En paraules»** (`report/words.py`): four template sentences (pattern, why the first, confidence, not evaluable) built only from grades, signs and the comparator, shown at the top of «Prediagnòstic» and in both reports. No LLM, so every word can be traced to a number. No change to the scoring.
- **Stack order:** some scanners give every station the same heights, so the stack is ordered by the region each series shows (pelvis, thigh, leg), then by height.
- **Duplicated series:** a series whose heights are already shown by another series of the same region is marked «dup.» and left out of the case total; it can still be opened alone. The eye icon hides a series from the case total. Both change only what the viewer shows: grades and ranking stay the same.

## Ranking as a strategy: "compat" (default) and "chance" (optional)

- **Strategy pattern** (`comparator/ranking.py`): `RankingStrategy` with `rank` and `compare`. Every strategy shares the compat score and the findings; it decides only the order and the verdict. `CompatRanking` is the default and gives exactly the previous results. `--ranking chance` (viewer, CLI, validation) selects `ChanceRanking` (`comparator/chance.py`), ported from the `comparator-chance-explain` branch.
- **"chance":** each sheet's compat is compared with the same grades shuffled 500 times among the sheet muscles (fixed seed). Sheets are ordered by z = (compat − chance) / sd. Verdicts: «Cap fitxa destaca» (best z not above the patient's own 95 % permutation threshold, or fewer than 6 graded sheet muscles), «No concloent» (z gap < 1), conclusive. Thresholds fixed on synthetic profiles only (by the branch author, not re-measured here). It removes the bias that made TK2 first on random, heavily affected grades (66 % → 17 %); on 7 real cases the top 3 stays at 4 of 7 (branch author's measurement), so it is offered as an option, not the default.
- **Verdict in one place:** `report/words.verdict` and `confidence` word the verdict for «En paraules», the Markdown report and the viewer badge, so the text is not duplicated.

## Long technical report on main (from the `scientific-report` branch)

- **Always available** in «Informe», next to the one-page PDF: «Descarregar l'informe extens». The server builds one self-contained HTML page (inline CSS, SVG and the Raleway font; no script) and the browser saves it; the server writes nothing to disk.
- **Rewritten, not merged:** the branch's `document.py` (1,153 lines) and `explain.py` depended on its own comparator. Here `report/scientific.py` only formats what the viewer already serves (`patient_view`, `report_view`, «En paraules», the verdict of the active ranking strategy), so it cannot disagree with the viewer and reuses the cached LLM text. Sections: summary, data and method, results per muscle and side, comparison with the literature (bars for every sheet, the chance level with `--ranking chance`, points each element adds or takes from the first sheet, with citation), interpretation, limitations, specialist's review, references.
- **One palette** (`report/style.py`): the colours of both reports, taken from the branch's unified style; a test fails if the viewer uses other values. (At that point no hospital name or logo; the logo came later, see «Vall d'Hebron logo and justified reports».)

## Screen themes (from the `scientific-report` branch)

- Four themes for the viewer: Clar (default), Vall d'Hebron (blue #004eb3 and Raleway), Fosc and Daltonisme (Mercuri grades on a blue scale, red/green avoided). Each is only a block of CSS variables on `html[data-theme]`; the chrome's literal colours became variables so no style is duplicated. The grade colours drawn by the script are read from the active theme.
- The choice is a screen preference stored in the browser (`localStorage`), never patient data. The printable and the long reports keep the one palette of `report/style.py`.

## Vall d'Hebron logo and justified reports

- The hospital's logo (`ui/logo/vh.svg`, unmodified) sits at the top of the sidebar and, only its symbol at 6 % opacity, in the bottom right corner of the Prediagnòstic screen, behind the content; never over the image screen, never printed. White in the Fosc theme by a CSS filter; no second drawn file.
- Both reports carry it at the top left (10 mm high) instead of the two-circle MuscleDecode mark; the scientific report embeds it so it still loads nothing from outside. Their running text is justified (`hyphens:auto`; references, tables and captions stay left-aligned) and their section titles share size, weight, case, spacing and colour.
