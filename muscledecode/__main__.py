"""Run the whole pipeline on one case and print the Catalan report (Markdown). Writes nothing to disk.

Usage:  python -m muscledecode <case folder> --musclemap <MuscleMap clone> [--papers <PDF folder>] [--llm]
"""

import argparse
from pathlib import Path

from muscledecode.comparator import compare, use
from muscledecode.comparator.sheets import load_sheets
from muscledecode.ingestion import ingest
from muscledecode.quantification import quantify
from muscledecode.report import make_report
from muscledecode.report.library import build_library
from muscledecode.report.writer import DEFAULT_MODEL, OllamaClient
from muscledecode.segmentation import segment_volume
from muscledecode.segmentation.musclemap import MuscleMapSegmenter


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("case", type=Path)
    parser.add_argument("--musclemap", required=True, type=Path)
    parser.add_argument("--papers", type=Path, help="folder with the papers (one subfolder per disease)")
    parser.add_argument("--llm", action="store_true", help=f"write two paragraphs with Ollama ({DEFAULT_MODEL})")
    parser.add_argument("--ranking", choices=("compat", "chance"), default="compat",
                        help="ranking strategy: compat (default) or chance (excess over shuffled grades)")
    args = parser.parse_args(argv)
    use(args.ranking)

    volumes, skipped = ingest(args.case)
    if not volumes:
        raise SystemExit(f"no axial T1 series ({len(skipped)} skipped)")
    segmenter = MuscleMapSegmenter(args.musclemap)
    results, signs = quantify(volumes, [segment_volume(segmenter, v) for v in volumes])
    library = build_library(args.papers, load_sheets()) if args.papers else None
    print(make_report(results, signs, compare(results, signs), library, OllamaClient() if args.llm else None))


if __name__ == "__main__":
    main()
