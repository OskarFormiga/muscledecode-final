"""§5 Local library: passages of the papers (article + page) and of the disease sheets, searched with BM25.

Literature only: no patient data ever enters the library.
"""

import logging
import math
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

WORDS_PER_PASSAGE = 120
TOKEN = re.compile(r"[^\W\d_]{3,}")
DEFINITION = re.compile(r"\b[A-Z][A-Z0-9-]{1,7}[:,]?\s+[A-Za-z][a-z-]+(?:\s[a-z-]+){0,3}\s*[;,]")   # "VL, vastus lateralis;"
CODE = re.compile(r"\b[A-Z][A-Z0-9-]{1,7}\b")


def is_noise(text):
    """Abbreviation glossaries, tables of codes and all-caps titles: nothing a sentence can be built on."""
    words = len(text.split()) or 1
    return len(DEFINITION.findall(text)) >= 8 or len(CODE.findall(text)) / words >= 0.2


@dataclass(frozen=True)
class Passage:
    citation: str                # article reference
    page: int | None
    disease: str                 # sheet disease id, or "globales" for general papers
    text: str


def tokens(text):
    return TOKEN.findall(text.lower())


class BM25:
    """Okapi BM25 over a list of texts."""

    def __init__(self, texts, k1=1.5, b=0.75):
        self.docs = [Counter(tokens(t)) for t in texts]
        self.lengths = [sum(d.values()) for d in self.docs]
        self.avg_length = sum(self.lengths) / max(len(self.docs), 1)
        df = Counter(word for d in self.docs for word in d)
        n = len(self.docs)
        self.idf = {w: math.log(1 + (n - f + 0.5) / (f + 0.5)) for w, f in df.items()}
        self.k1, self.b = k1, b

    def scores(self, query):
        words = set(tokens(query))
        out = []
        for doc, length in zip(self.docs, self.lengths):
            norm = self.k1 * (1 - self.b + self.b * length / self.avg_length)
            out.append(sum(self.idf[w] * doc[w] * (self.k1 + 1) / (doc[w] + norm) for w in words if w in doc))
        return out


class Library:
    def __init__(self, passages):
        self.passages = list(passages)
        self.index = BM25([p.text for p in self.passages])

    def search(self, query, diseases, k):
        """Best k passages of these diseases (and general papers) for the query."""
        allowed = set(diseases) | {"globales"}
        ranked = sorted(zip(self.index.scores(query), range(len(self.passages))), reverse=True)
        return [self.passages[i] for score, i in ranked if score > 0 and self.passages[i].disease in allowed][:k]


def pdf_passages(folder, sheets):
    """Every PDF page cut into ~120-word passages. The first subfolder is the disease (col6/, TK2/, globales/)."""
    from pypdf import PdfReader

    logging.getLogger("pypdf").setLevel(logging.ERROR)
    folder = Path(folder)
    citation = {Path(r["file"]).name: r["cite"] for r in sheets["refs"] if r.get("file")}
    for pdf in sorted(folder.rglob("*.pdf")):
        disease = pdf.relative_to(folder).parts[0].lower()
        for page_number, page in enumerate(PdfReader(pdf).pages, 1):
            words = (page.extract_text() or "").split()
            for start in range(0, len(words), WORDS_PER_PASSAGE):
                text = " ".join(words[start:start + WORDS_PER_PASSAGE])
                if not is_noise(text):
                    yield Passage(citation.get(pdf.name, pdf.stem), page_number, disease, text)


def sheet_passages(sheets):
    """Verified verbatim quotes of the disease sheets."""
    citation = {r["id"]: r["cite"] for r in sheets["refs"]}
    for cell in sheets["cells"] + sheets["sign_cells"]:
        if cell.get("quote_verified") and cell.get("quote"):
            subject = cell.get("muscle") or cell.get("sign")
            yield Passage(citation.get(cell["ref"], cell["ref"]), cell.get("page"), cell["disease"],
                          f"{subject.replace('_', ' ')}: {cell['quote']}")


def build_library(papers_folder, sheets):
    return Library([*pdf_passages(papers_folder, sheets), *sheet_passages(sheets)])
