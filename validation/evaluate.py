"""§4.4 Validation, outside the clinical flow: is the real disease in the top 3?

Nothing is fitted on the cases (fixed thresholds and weights), so each case is already out of sample:
this is the leave-one-out of the technical description. With 8 cases it is a proof of concept.

Usage:  python -m validation.evaluate --cases <folder> --musclemap <MuscleMap clone>
<folder> has one subfolder per case, named by its disease id in the sheets (col6, lama2, ...).
Only prints aggregates. Writes nothing to disk.
"""

import argparse
import time
from pathlib import Path

from muscledecode.comparator import rank, use
from muscledecode.comparator.sheets import load_sheets
from muscledecode.ingestion import ingest
from muscledecode.quantification import quantify
from muscledecode.segmentation import segment_volume
from muscledecode.segmentation.musclemap import MuscleMapSegmenter


def evaluate_case(folder, segmenter):
    volumes, _ = ingest(folder)
    if not volumes:
        return None
    masks = [segment_volume(segmenter, v) for v in volumes]
    results, signs = quantify(volumes, masks)
    return results, rank(results, signs)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--cases", required=True, type=Path)
    parser.add_argument("--musclemap", required=True, type=Path)
    parser.add_argument("--ranking", choices=("compat", "chance"), default="compat",
                        help="ranking strategy: compat (default) or chance (excess over shuffled grades)")
    args = parser.parse_args(argv)
    use(args.ranking)

    diseases = {d["id"] for d in load_sheets()["diseases"]}
    segmenter = MuscleMapSegmenter(args.musclemap)
    print(f"device: {segmenter.device}")
    in_top3 = evaluated = 0
    for folder in sorted(p for p in args.cases.iterdir() if p.is_dir()):
        disease = folder.name.lower()
        if disease not in diseases:
            continue
        start = time.time()
        outcome = evaluate_case(folder, segmenter)
        if outcome is None:
            print(f"{disease:6s} skipped: no axial T1 series")
            continue
        results, ranking = outcome
        graded = [r for r in results if r.grade is not None]
        evaluated += 1
        if ranking[0].compat is None:
            print(f"{disease:6s} no sheet muscle could be graded | {time.time() - start:.0f} s")
            continue
        position = next(i for i, c in enumerate(ranking, 1) if c.disease == disease)
        in_top3 += position <= 3
        print(f"{disease:6s} position {position:2d} | compat {ranking[position - 1].compat} | "
              f"1st {ranking[0].disease} ({ranking[0].compat}) | graded {len(graded)} | "
              f"affected {sum(r.grade >= 2 for r in graded)} | spared {sum(r.grade <= 1 for r in graded)} | "
              f"not evaluable {len(results) - len(graded)} | {time.time() - start:.0f} s")
    print(f"real disease in the top 3: {in_top3} of {evaluated} (chance with 10 sheets: ~{0.3 * evaluated:.1f})")


if __name__ == "__main__":
    main()
