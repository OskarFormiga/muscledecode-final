# Plan · muscledecode-final

The reference is [`descripcion_tecnica_v2.md`](descripcion_tecnica_v2.md). Each code folder matches one of its sections.
**A** = team repo `muscledecode` · **B** = local viewer (`musclemap_visor.py`, `analisi.py`, `visor.html`).

## Structure

```
muscledecode-final/
├─ docs/            descripcion_tecnica_v2.md · PLAN.md · DECISIONS.md
├─ muscledecode/
│  ├─ contract.py           §0  in-memory objects passed between blocks
│  ├─ ingestion/            §1  DICOM series → volumes in memory
│  ├─ segmentation/         §2  isolated module (Ports & Adapters)
│  │  ├─ port.py                interface: Volume → Mask
│  │  ├─ musclemap.py           MuscleMap wholebody 1.4 adapter
│  │  └─ pediatric_scale.py     5 slices × 5 factors, the one that finds most muscle wins
│  ├─ quantification/       §3
│  │  ├─ regions.py             label → muscle/side/region, "no avaluable", single stack per patient
│  │  ├─ fat.py                 N4, references subcutaneous fat / muscle p10, % per pixel
│  │  ├─ mercuri.py             10/30/60/90, ±10 % stability
│  │  └─ signs.py               S1–S11
│  ├─ comparator/           §4  28-muscle whitelist → ranking → top 3 / "no concloent"
│  │  └─ patrones_musculares.json
│  ├─ report/               §5  local BM25 · local LLM · citation and grade check
│  └─ ui/                   §6  local server + visor.html in Catalan
├─ validation/              §4.4 leave-one-out (outside the clinical flow)
└─ tests/                   one synthetic case for the whole pipeline
```

## Contract between blocks (in memory)

Based on A's `case.json v1` schema (`docs/CONTRATO.md` in A), with one change: the reference asks for **nothing on disk**, so images and masks are in-memory objects (array + spacing + geometry) instead of file paths. `case.json` remains as export format.

```
Ingestion ──Volume──▶ Segmentation ──Mask──▶ Quantification ──muscles+signs──▶ Comparator ──pattern_match──▶ Report ─▶ UI
```

## Which version wins per block

| § | Block | Base | Why | Taken from the other |
|---|---|---|---|---|
| 1 | Ingestion | **A** | Tests, duplicate detection, sequence filters | Done: rewritten, in memory (see DECISIONS.md) |
| 2 | Segmentation | **A** | Already tries factors 1.25–2.4 as in §2.1 | From B: in-memory execution. Wrapped behind `port.py` |
| 3 | Quantification | **B** | Follows §3.2 exactly: N4, subcutaneous = 100 %, p10 = 0 %, thresholds 10/30/60/90. A uses 10/30/50/75 and `min(p10, fat/2.5)` and gets 2/8 in the top 3 | From A: "not gradable" on low contrast, "no avaluable", fat distribution (S1–S3) |
| 4 | Comparator | **A** | Tested; signs weigh 3; `pattern_match` output | From B: "no concloent" threshold and LOO in `validation/` |
| 5 | Report | **A** | Local LLM on loopback only, citation and number validator, gaps for the specialist | Missing: **BM25 over the 54 local papers** (A only retrieves from the sheets) |
| 6 | Interface | **B** | The only existing UI, already in Catalan | Reads the contract instead of recomputing |

> Block 3 caveat: A froze its configuration before seeing its results. If we improve grades after seeing them, it is not a blind validation and must be said at the demo.

## Schedule (Madrid time)

| When | What | Check |
|---|---|---|
| Sat 19:00–20:00 | Contract, structure, synthetic test case | `pytest` green |
| Sat 20:00–22:00 | Blocks 1 and 2 behind the port, plus an **end-to-end path** with provisional grades | 1 case: DICOM → muscle table |
| Sat 22:00–01:00 | **Block 3 (priority)**: B's fat + A's checks, rerun the 9 cases | Top 3 vs A's 2/8, same comparator |
| Sat 01:00–02:30 | Block 4: whitelist, "no concloent", LOO | Reproducible LOO |
| Sun 08:00–10:00 | Block 6: viewer reads the contract | Full local demo |
| Sun 10:00–11:30 | Block 5: report with BM25 | Report without invented citations |
| Sun 11:30–12:00 | Freeze and rehearse | Hacking ends 12:00 |
| Sun 13:30 | **DemoFair** | |
