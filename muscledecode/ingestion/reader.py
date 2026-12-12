"""Read only the DICOM header tags we need and group slices by series."""

import os
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import SimpleITK as sitk

# Whitelist: only these tags are read. Nothing that identifies the patient.
SERIES_UID = "0020|000e"
FRAME_UID = "0020|0052"        # FrameOfReferenceUID: same station = same coordinate system
DESCRIPTION = "0008|103e"
MODALITY = "0008|0060"
ORIENTATION = "0020|0037"
POSITION = "0020|0032"
PIXEL_SPACING = "0028|0030"
INVERSION_TIME = "0018|0082"


@dataclass(frozen=True)
class Slice:
    path: Path
    position: np.ndarray       # ImagePositionPatient (mm)


@dataclass
class Series:
    description: str
    modality: str
    frame: str
    orientation: np.ndarray    # ImageOrientationPatient: 6 direction cosines (row, column)
    pixel_mm: float
    inversion_time: float | None
    slices: list

    @property
    def normal(self):
        return np.cross(self.orientation[:3], self.orientation[3:])

    @property
    def z_range(self):
        """Extent of the series along its normal (mm)."""
        z = [float(s.position @ self.normal) for s in self.slices]
        return min(z), max(z)


def _numbers(text):
    return np.array([float(v) for v in text.split("\\")]) if text else None


def _header(path):
    """Whitelisted tags, or None if the file is not a DICOM slice with geometry."""
    reader = sitk.ImageFileReader()
    reader.SetImageIO("GDCMImageIO")
    reader.SetFileName(str(path))
    try:
        reader.ReadImageInformation()
    except RuntimeError:
        return None
    get = lambda key: reader.GetMetaData(key).strip() if reader.HasMetaDataKey(key) else ""
    if not (get(SERIES_UID) and get(ORIENTATION) and get(POSITION)):
        return None
    return {key: get(key) for key in
            (SERIES_UID, FRAME_UID, DESCRIPTION, MODALITY, ORIENTATION, POSITION, PIXEL_SPACING, INVERSION_TIME)}


def read_series(folder):
    """Walk the folder and return one Series per SeriesInstanceUID."""
    folder = Path(folder)
    if not folder.is_dir():
        raise FileNotFoundError("input folder does not exist")   # no path: it may contain the patient name
    groups = defaultdict(list)
    for root, _, files in os.walk(folder):
        for name in files:
            path = Path(root) / name
            header = _header(path)
            if header:
                groups[header[SERIES_UID]].append((path, header))

    series = []
    for slices in groups.values():
        first = slices[0][1]
        pixel = _numbers(first[PIXEL_SPACING])
        ti = first[INVERSION_TIME]
        series.append(Series(
            description=first[DESCRIPTION],
            modality=first[MODALITY],
            frame=first[FRAME_UID],
            orientation=_numbers(first[ORIENTATION]),
            pixel_mm=float(pixel[0]) if pixel is not None else float("nan"),
            inversion_time=float(ti) if ti else None,
            slices=[Slice(path, _numbers(h[POSITION])) for path, h in slices],
        ))
    return series
