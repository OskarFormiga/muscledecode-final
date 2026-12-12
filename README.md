# MuscleDecode · integrated version

Prototype for the **MuscleDecode** challenge (Vall d'Hebron, BitsxlaMarató 2026): describe, muscle by muscle, what a T1 muscle MRI of a child with a rare neuromuscular disease shows (fat infiltration, atrophy, which muscles are affected and which are spared) and compare it with published patterns.

**It is not a diagnosis.** It is a support tool for specialists. Everything runs locally.

The technical reference is [`docs/descripcion_tecnica_v2.md`](docs/descripcion_tecnica_v2.md). The user interface and the report are in Catalan; the code is in English.

## How it is built

We start from scratch and add the code **block by block**, comparing the two existing versions:

- **A**: the team repo `muscledecode` (CLI with tests, `case.json` as contract).
- **B**: the local viewer (`musclemap_visor.py`, `analisi.py`, `visor.html`).

For each block: what each version does, with what evidence, what we keep and why. The decision goes into [`docs/DECISIONS.md`](docs/DECISIONS.md) before the code. Every change goes through a pull request.

## Blocks

| # | Block | Input → output | Status |
|---|---|---|---|
| 1 | DICOM ingestion | case folder → axial T1 series with geometry | done |
| 2 | Segmentation (MuscleMap) | series → label mask | done |
| 3 | Fat and grade per muscle | image + mask → fat %, grade 0–4, signs | done |
| 4 | Comparator | grades + signs → compatibility with the disease sheets, top 3 | done |
| 5 | Report | case → Catalan report with verified citations | done |
| 6 | Interface | cases folder → Catalan viewer on 127.0.0.1 | done |

## Data rules (mandatory)

1. No patient data enters the repo: no DICOM, NIfTI, masks, screenshots of a case or inventories.
2. Data lives outside the repo folder.
3. Always `git add` with explicit paths. Never `git add .` or `git add -A`. Run `git status -sb` before each commit.
4. No images or DICOM headers to cloud services.
5. Tests use synthetic data only.

## Run the tests

```
pip install -e .[test]
pytest
```

To run the evaluation on the 8 labelled cases or open the viewer, see [`docs/RUN.md`](docs/RUN.md).
