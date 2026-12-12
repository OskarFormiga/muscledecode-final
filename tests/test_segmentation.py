import numpy as np

from muscledecode.ingestion import ingest
from muscledecode.segmentation import segment_volume
from tests import synthetic

THIGH_MUSCLE, FEMUR = 7101, 6171


class FakeSegmenter:
    """Finds the muscle only at ×2.0, and only the femur (not counted) at ×1.75."""

    name = "fake"

    def segment(self, volume, scale):
        labels = np.zeros(volume.data.shape, np.int16)
        if scale == 2.0:
            labels[volume.data == synthetic.MUSCLE] = THIGH_MUSCLE
        if scale == 1.75:
            labels[volume.data == synthetic.CORTEX] = FEMUR
        return labels


def test_scale_with_most_muscle_wins_and_mask_keeps_the_grid(dicom_case):
    [volume], _ = ingest(dicom_case)
    mask = segment_volume(FakeSegmenter(), volume)
    assert mask.scale == 2.0
    assert mask.labels.shape == volume.data.shape
    assert mask.warnings == ()
