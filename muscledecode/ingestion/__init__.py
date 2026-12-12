"""§1 Ingestion: DICOM folder → axial T1 volumes in memory."""

from muscledecode.ingestion.curation import select
from muscledecode.ingestion.loader import load
from muscledecode.ingestion.reader import read_series


def ingest(folder):
    """Return (volumes, skipped). Nothing is written to disk."""
    series, skipped = select(read_series(folder))
    return [load(s) for s in series], skipped
