"""Disease sheets: 10 diseases × 28 muscles + 11 signs, each cell with a verbatim citation (literature only)."""

import json
from functools import lru_cache
from pathlib import Path

SHEETS_PATH = Path(__file__).with_name("patrones_musculares.json")


@lru_cache(maxsize=1)
def load_sheets():
    with open(SHEETS_PATH, encoding="utf-8") as f:
        return json.load(f)
