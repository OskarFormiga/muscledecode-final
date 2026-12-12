# Report · block 4 evaluation on the GPU PC (8 GB)

Run on 12/12/2026 by the "powerful PC" role, following `docs/RUN.md` §1–3. **No code in the repo was changed.** This report lists what failed, how it was worked around outside the repo, and a proposal for whoever integrates it.

## Machine and code

- Windows 11, RTX 4060 Laptop (8 GB VRAM), 32 GB RAM.
- Python 3.11 (uv), `torch==2.4.1+cu121`, MuscleMap `requirements.txt` (numpy 1.24.4, monai 1.3.2), MuscleMap at commit `35a2138`, wholebody weights downloaded on first run.
- Code evaluated: `main` at `1467de9` (block 4 merged). Blocks 5–6 (#5, #6) do not touch `muscledecode/segmentation/musclemap.py`, so the GPU issue below still applies to the current `main`.

## Result

`python -m validation.evaluate` (with the in-memory patch of §3), aggregate lines only:

```
col6   position  5 | compat 77.4 | 1st tk2 (85.3)   | graded 57 | affected 41 | spared 16 | not evaluable 4 | 133 s
dmd    skipped: no axial T1 series
lama2  position  1 | compat 84.2 | 1st lama2 (84.2) | graded 63 | affected 43 | spared 20 | not evaluable 0 | 115 s
lmna   position  1 | compat 84.1 | 1st lmna (84.1)  | graded 66 | affected 24 | spared 42 | not evaluable 0 | 128 s
ryr1   position  3 | compat 84.0 | 1st tk2 (87.4)   | graded 63 | affected 36 | spared 27 | not evaluable 0 | 133 s
sepn1  skipped: no axial T1 series
sma    position  7 | compat 57.5 | 1st tk2 (63.8)   | graded 68 | affected 19 | spared 49 | not evaluable 0 | 65 s
tk2    position  2 | compat 72.1 | 1st dmd (76.5)   | graded 66 | affected 13 | spared 53 | not evaluable 0 | 137 s
tpm3   position  8 | compat 36.8 | 1st lmna (55.4)  | graded 68 | affected 3  | spared 65 | not evaluable 0 | 46 s
ttn    position  7 | compat 63.5 | 1st lama2 (83.2) | graded 55 | affected 40 | spared 15 | not evaluable 5 | 523 s
real disease in the top 3: 4 of 8 (chance with 10 sheets: ~2.4)
```

**4 of 8 in the top 3** (frozen pipeline of the old repo: 2 of 8). Total ≈ 22 min on the GPU. As RUN.md says, thresholds were chosen after seeing earlier results: not a blind validation.

Observations:
- sma and tpm3 come out with very few affected muscles (19 and 3 of 68): the same pattern as in the old repo, so their low position comes from the grades (block 3), not from the comparator.
- tk2 is the first candidate in 3 cases (col6, ryr1, sma).
- The `sepn1` folder is empty, so it is skipped like `dmd`.

## Issues found

### 1. `pip install -e .[test]` fails

Setuptools finds two top-level packages in a flat layout (`muscledecode`, `validation`) and refuses to build. Proposed fix in `pyproject.toml`:

```toml
[tool.setuptools.packages.find]
include = ["muscledecode*"]
```

`validation` runs with `python -m` from the repo root, so it does not need to be packaged. Workaround used: install `numpy scipy SimpleITK pytest` directly. Tests: 10 passed.

### 2. CUDA out of memory in MuscleMap post-processing (8 GB)

`MuscleMapSegmenter.segment` runs `Invertd` on the full probability map (every class at once) on the GPU. On the first case it tried to allocate 4.5 GB more with the card full: `torch.OutOfMemoryError`.

### 3. Moving the post-processing to the CPU is not enough

With `prediction = prediction.cpu()` before `self.post`, col6 and lama2 pass, but on lmna the CPU inversion used ~20 GB of RAM, the machine started swapping and the case was stuck for more than 25 min. It was stopped.

## Proposal: invert by groups of classes on the GPU, keep a running argmax

Replace, in `segment()`, the single `self.post(...)` call with this. It inverts 8 channels at a time and keeps the running maximum and its class index, then applies the rest of `self.post` (Squeeze + RemapLabels) as before:

```python
invert = self.post.transforms[0]                       # Invertd
best_val = best_idx = None
for start in range(0, prediction.shape[1], CHUNK):     # CHUNK = 8
    inv = invert({"pred": prediction[0, start:start + CHUNK], "image": prepared["image"]})["pred"]
    val, idx = torch.as_tensor(inv).to(self.device).max(dim=0)
    idx = idx + start
    if best_val is None:
        best_val, best_idx = val, idx
    else:
        better = val > best_val                        # strict: ties keep the lowest class, like argmax
        best_val = torch.where(better, val, best_val)
        best_idx = torch.where(better, idx, best_idx)
data = {"pred": best_idx[None].cpu()}
for t in self.post.transforms[2:]:                     # skip AsDiscreted: argmax already done
    data = t(data)
labels = self.mm_util.connected_chunks(np.asarray(data["pred"]).astype(np.int16))
```

This is what produced the result above. It was applied as an in-memory monkeypatch from a script outside the repo.

**Pros**
- Exact: same labels as inverting every channel and taking the argmax (inversion is per channel; the running max with a strict `>` resolves ties to the lowest class index, like `argmax`). col6 gave the same line with the CPU version and with this one.
- Peak memory goes down to about CHUNK/N of the full map: fits in 8 GB VRAM and in RAM.
- Faster: col6 took 133 s against 204 s with the post-processing on the CPU.
- Small and local: only `segment()` changes. Large GPUs and CPU keep working.

**Cons**
- It relies on the order of `self.post` (Invertd first, AsDiscreted second). It is better to build the two pieces separately than to index `transforms[...]`.
- `CHUNK` is fixed at 8. Smaller GPUs may need it lower, so make it a parameter.
- `Invertd` has `device=cpu`, so each group goes to the CPU and back. Building that `Invertd` with the segmenter's device avoids the round trip.
- It changes block 2 (segmentation), which is already closed. It deserves its own PR with a synthetic test that compares it with the single-call version on a small map.

## Data

Nothing from the cases was written to the repo or to disk by the pipeline. This report only has the aggregate lines that `validation.evaluate` prints.
