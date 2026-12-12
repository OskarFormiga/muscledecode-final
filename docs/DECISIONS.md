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
