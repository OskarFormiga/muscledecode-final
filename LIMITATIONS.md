# Limitations

MuscleDecode is a hackathon prototype and a support tool. **It does not diagnose.** These are the limitations we know of, grouped by where they come from.

## Data

- **Very few cases.** One case per disease in the cohort we had. No result can be generalised, and nothing was trained on these cases.
- **Not a blind validation.** Thresholds and rules were chosen after seeing the cases, so the «real disease in the top 3» count is optimistic.
- **Only 10 diseases** have a sheet. A patient with any other disease will still get a top 3 from these 10.
- **Imbalance in the literature.** Some sheets rest on many pediatric papers, others on few; the TK2 and TPM3 descriptions are mostly from adults.

## Image

- **T1 only, not Dixon.** Fat % is estimated from T1 intensity after bias correction. It is not a measured fat fraction and can be fooled by coil shading, motion or partial volume.
- **TIRM/STIR is not graded.** Oedema (inflammation) is not quantified; fat-suppressed series are skipped or shown for viewing only.
- **Slice thickness.** Thick axial slices (≈ 8 mm) can miss small muscles or blend neighbours.
- **Series geometry.** Stations are ordered by the region the segmentation sees. If segmentation finds no bones in a series, its place in the stack falls back to its height.

## Segmentation

- **MuscleMap is trained on adults.** We show the child's anatomy at a larger pixel size, but small or very infiltrated muscles can be missed.
- **A muscle that is not found is «no avaluable», not healthy.** In severe disease the muscles most replaced by fat are the ones most likely to be missed, which removes exactly the evidence we need.
- **Not validated against manual masks** on pediatric data.

## Grades and signs

- **Mercuri 0–4 from fixed thresholds** on the estimated fat %, with a ±10 % stability check. Borderline muscles are flagged, not resolved.
- **Most affected side.** The comparator uses the worse side of each muscle; asymmetry is shown but not scored.
- **Signs S1–S3 are experimental** image measurements without validation. S4–S11 are simple rules on the grades; the numeric limits are our choice.

## Comparator

- **Compatibility is not a probability.** It is a 0–100 agreement score with fixed weights from the sheets. A high score means «similar to the published pattern», not «likely to have the disease».
- **«No concloent»** is shown when the first two are within 5 points; the cut-off is our decision.
- **Patterns change with age and stage.** A sheet describes a typical pattern; early or late disease may not match it.

## Report and LLM

- **The «En paraules» sentences and the findings summary are templates**, not the LLM: they say what the numbers say and nothing more.
- **The interpretation is written by a local LLM** (`qwen3:8b`) from retrieved passages. A checker removes sentences with invented citations, grades that do not match the table or diagnostic wording, but it cannot catch every subtle error.
- **Retrieval is keyword-based (BM25)** over the provided papers only.

## Scope

- Not a medical device, not validated clinically, not for clinical decisions.
- Runs on one local PC; no authentication, no audit trail, no PACS integration.
- The specialist's corrections and validation live in the browser session only.
