"""§6 Every case of a folder run through blocks 1–4 in a background thread, kept in memory only.

Cases are shown as "Cas 01", "Cas 02"…: folder names (often the disease) reach the viewer only with
names=True. A case uploaded from the viewer is read from a temporary folder, which is then deleted.
"""

from collections import Counter
import shutil
import threading
import time
import traceback
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from muscledecode import labels
from muscledecode.comparator import compare
from muscledecode.contract import Comparison, Mask, Volume
from muscledecode.ingestion import FAT_SUPPRESSED, ingest, ingest_view_only
from muscledecode.quantification import fat_maps, quantify, regions
from muscledecode.segmentation import segment_volume


ANATOMY = {"pelvis": 0, "thigh": 1, "leg": 2}   # head to feet


def main_region(slice_regions):
    """The region most slices of a series show (pelvis, thigh, leg), or None."""
    count = Counter(r for rs in slice_regions for r in rs.values() if r)
    return count.most_common(1)[0][0] if count else None


def duplicates(volumes, stack, main=None):
    """{series index: index of the shown series it repeats}: series with no slice in the stack whose heights
    are mostly (≥ 50 %) covered by one shown series of the same region."""
    main = main or [None] * len(volumes)
    shown = {i for i, _, _ in stack}
    out = {}
    for i, v in enumerate(volumes):
        if i in shown:
            continue
        z = regions.slice_z_mm(v)
        lo, hi = float(min(z)), float(max(z))
        same = [j for j in shown if main[j] == main[i]]
        best = max(same, default=None, key=lambda j: _overlap(lo, hi, volumes[j]))
        if best is not None and _overlap(lo, hi, volumes[best]) >= 0.5 * max(hi - lo, 1e-6):
            out[i] = best
    return out


def _overlap(lo, hi, volume):
    z = regions.slice_z_mm(volume)
    return max(0.0, min(hi, float(max(z))) - max(lo, float(min(z))))


def viewer_stack(volumes, keep, main=None):
    """Patient stack head to feet, each height once: [(series index, z, z_mm)].

    Series are ordered by the region they show (pelvis, thigh, leg) and then by height: scanners that
    move the table per station can give every station the same heights, so height alone is not enough.
    A height acquired twice for the same region (repeated with another field of view) is shown from the
    series with the widest field of view, so scrolling never jumps between them.
    """
    def fov_mm2(v):
        return v.data.shape[1] * v.spacing_mm[1] * v.data.shape[2] * v.spacing_mm[0]

    main = main or [None] * len(volumes)
    shown = []
    for i in sorted(range(len(volumes)), key=lambda i: -fov_mm2(volumes[i])):
        z_mm, half = regions.slice_z_mm(volumes[i]), volumes[i].spacing_mm[2] / 2
        shown += [(i, z, float(z_mm[z])) for z in sorted(keep[i])
                  if all(abs(z_mm[z] - h) >= half for j, _, h in shown if main[j] == main[i])]
    return sorted(shown, key=lambda e: (ANATOMY.get(main[e[0]], 1), -e[2]))


@dataclass
class Series:
    key: str
    patient: str
    description: str
    status: str = "pendent"          # pendent → processant → fet | error · exclosa (curation)
    reason: str = ""
    volume: Volume | None = None
    mask: Mask | None = None
    fat: np.ndarray | None = None
    regions: list = field(default_factory=list)      # per slice: {'L': region or None, 'R': ...}
    label_values: tuple = ()                          # lower-limb labels present; index + 1 = value in /capa
    seconds: float = 0.0
    duplicate_of: str | None = None                   # key of the series whose slices are shown at its heights


@dataclass
class Patient:
    id: str
    folder: Path
    series: list = field(default_factory=list)
    results: list | None = None
    signs: dict | None = None
    comparison: Comparison | None = None
    stack: list = field(default_factory=list)        # [(series key, z, z_mm)], head first
    view_only: str | None = None                      # why the case is only shown (no T1): no grades, no ranking
    label: str = ""                                   # what the viewer shows: the id, the folder or the uploaded name
    temporary: bool = False                           # uploaded: its folder is deleted once read
    started: bool = False

    def done(self):
        return [s for s in self.series if s.status == "fet"]


VIEW_ONLY = "Seqüència amb greix suprimit (TIRM/STIR): no apta per graduar la infiltració grassa."


class Cases:
    def __init__(self, folder, segmenter, build_library=None, names=False):
        folders = sorted(p for p in Path(folder).iterdir() if p.is_dir() and any(p.iterdir()))
        self.patients = {}
        for i, p in enumerate(folders, 1):
            pid = f"Cas {i:02d}"
            self.patients[pid] = Patient(pid, p, label=p.name if names else pid)
        self.segmenter, self.build_library = segmenter, build_library
        self.library, self.log, self.current, self.finished = None, [], None, False
        self._lock, self._thread = threading.Lock(), None

    def add(self, folder, label=""):
        """Queue an uploaded case (a temporary folder, deleted once read); returns its id."""
        with self._lock:
            pid = f"Cas {len(self.patients) + 1:02d}"
            self.patients[pid] = Patient(pid, Path(folder), label=label.strip() or pid, temporary=True)
            self.finished = False
            if self._thread is None:                  # otherwise the running loop picks it up
                self.start()
        return pid

    def series(self, key):
        return next((s for p in self.patients.values() for s in p.series if s.key == key), None)

    def start(self):
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def _note(self, text):
        self.log.append(f"{time.strftime('%H:%M:%S')} {text}")

    def _run(self):
        while True:                                   # again while cases are uploaded during a run
            with self._lock:
                new = [p for p in self.patients.values() if not p.started]
                if not new:
                    self.current, self.finished, self._thread = None, True, None
                    return
                for p in new:
                    p.started = True
            self._run_once(new)

    def _ingest(self, p):
        try:
            volumes, skipped = ingest(p.folder)
            if not volumes and (volumes := ingest_view_only(p.folder)):
                p.view_only, skipped = VIEW_ONLY, [s for s in skipped if s.reason != FAT_SUPPRESSED]
        finally:
            if p.temporary:
                shutil.rmtree(p.folder, ignore_errors=True)
        p.series = [Series(f"c{p.id[-2:]}s{i}", p.id, v.description, volume=v) for i, v in enumerate(volumes)]
        p.series += [Series(f"c{p.id[-2:]}x{i}", p.id, s.description, "exclosa", s.reason)
                     for i, s in enumerate(skipped)]
        self._note(f"{p.id}: {len(volumes)} sèries T1 axials, {len(skipped)} excloses")

    def _run_once(self, new):
        for p in new:
            try:
                self._ingest(p)
            except Exception:
                traceback.print_exc()
                self._note(f"{p.id}: no s'ha pogut llegir")
        if self.build_library and self.library is None:
            self._note("Indexant la literatura…")
            self.library = self.build_library()
        todo = [s for p in new for s in p.series if s.status == "pendent"]
        for p in new:
            try:
                self._process(p, todo)
            except Exception:                         # one bad case must not stop the others
                traceback.print_exc()                 # local console only; the viewer gets no paths
                for s in p.series:
                    if s.status != "exclosa":
                        s.status, s.reason = "error", "error en processar la sèrie"
                self._note(f"{p.id}: error")
        self._note("Fet.")

    def _process(self, p, todo):
        series = [s for s in p.series if s.status == "pendent"]
        for s in series:
            self.current = {"i": todo.index(s) + 1, "n": len(todo), "pct": 0}
            s.status, start = "processant", time.time()
            s.mask = segment_volume(self.segmenter, s.volume)
            s.seconds = round(time.time() - start, 1)
        if not series:
            return
        volumes, masks = [s.volume for s in series], [s.mask for s in series]
        fat = [None] * len(series) if p.view_only else fat_maps(volumes, masks)
        if not p.view_only:
            p.results, p.signs = quantify(volumes, masks, fat)
            p.comparison = compare(p.results, p.signs)
        for s, f in zip(series, fat):
            s.fat, s.regions = f, [regions.slice_region(z) for z in s.mask.labels]
            s.label_values = tuple(int(v) for v in np.unique(s.mask.labels)
                                   if v in labels.LOWER_LIMB and labels.name(int(v)))
        keep = regions.single_stack(volumes, [s.regions for s in series])
        main = [main_region(s.regions) for s in series]
        shown = viewer_stack(volumes, keep, main)
        p.stack = [(series[i].key, z, z_mm) for i, z, z_mm in shown]
        for i, j in duplicates(volumes, shown, main).items():
            series[i].duplicate_of = series[j].key
        for s in series:
            s.status = "fet"
        self._note(f"{p.id}: només visualització" if p.view_only else f"{p.id}: {len(p.results)} músculs quantificats")
