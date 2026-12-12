"""§1 Ingestion: DICOM folder → axial T1 volumes in memory."""

from muscledecode.ingestion.curation import FAT_SUPPRESSED, select, view_only
from muscledecode.ingestion.loader import load
from muscledecode.ingestion.reader import read_series


def ingest(folder):
    """Return (volumes, skipped). Nothing is written to disk."""
    series, skipped = select(read_series(folder))
    return [load(s) for s in series], skipped


def ingest_view_only(folder):
    """Fat-suppressed axial volumes, for a case with no T1: shown with their segmentation, never graded."""
    return [load(s) for s in view_only(read_series(folder))]
