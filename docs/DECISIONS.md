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
