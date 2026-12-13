"""One palette for every report: the viewer's printable report and the scientific report.

Colours measured on vallhebron.com (blue accent, greys) plus the Mercuri grade scale of the viewer. Both reports carry
the Vall d'Hebron logo (trademark of its owner, `ui/logo/vh.svg`, unmodified) at the top left. A test checks that
visor.html uses these same values.
"""

import base64
from functools import lru_cache
from pathlib import Path

PALETTE = {
    "acc": "#004eb3",       # accent: bands, headings, bars
    "ink": "#212529",       # text
    "mut": "#666",          # secondary text
    "line": "#d5d5d5",      # borders
    "bg": "#f3f3f3",        # header cells, notes
    "g0": "#d5ead8", "g1": "#c3dc98", "g2": "#efd277", "g3": "#eaa064", "g4": "#c0473a",   # Mercuri 0–4
}
SANS = 'Raleway,"Segoe UI",Arial,"Helvetica Neue",sans-serif'
FONT = Path(__file__).resolve().parents[1] / "ui" / "fonts" / "Raleway-wght.ttf"   # SIL OFL 1.1
LOGO = Path(__file__).resolve().parents[1] / "ui" / "logo" / "vh.svg"   # Vall d'Hebron logo, unmodified
LOGO_ALT = "Vall d'Hebron Barcelona Hospital Campus"


@lru_cache(maxsize=1)
def font_face():
    """@font-face with Raleway embedded, so a saved HTML report looks the same on any PC, offline."""
    data = base64.b64encode(FONT.read_bytes()).decode()
    return ('@font-face{font-family:"Raleway";font-weight:100 900;'
            f'src:url(data:font/ttf;base64,{data}) format("truetype")}}')


@lru_cache(maxsize=1)
def logo_uri():
    """The Vall d'Hebron logo as a data URI, so the saved scientific report loads nothing from outside."""
    return "data:image/svg+xml;base64," + base64.b64encode(LOGO.read_bytes()).decode()


def css_variables():
    return ":root{" + "".join(f"--{k}:{v};" for k, v in PALETTE.items()) + "}"
