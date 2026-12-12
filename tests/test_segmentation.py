import numpy as np
import pytest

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


def test_grouped_argmax_gives_the_same_labels_as_inverting_all_classes():
    torch = pytest.importorskip("torch")
    pytest.importorskip("monai")
    from monai.data import MetaTensor
    from monai.transforms import Compose, Invertd, Orientationd, Spacingd

    from muscledecode.segmentation.musclemap import grouped_argmax

    pre = Compose([Orientationd(keys=["image"], axcodes="RAS"),
                   Spacingd(keys=["image"], pixdim=(1.0, 1.0, 1.0), mode="bilinear")])
    image = MetaTensor(torch.rand(1, 12, 10, 4), affine=torch.diag(torch.tensor([-0.7, -0.7, 3.0, 1.0])))
    prepared = pre({"image": image})                    # flipped and resampled, as before the model
    torch.manual_seed(0)
    scores = torch.rand(19, *prepared["image"].shape[1:]).round(decimals=1)       # 19 classes, with ties
    prediction = MetaTensor(scores, affine=prepared["image"].affine)              # like the model's output
    invertd = Invertd(keys="pred", transform=pre, orig_keys="image", nearest_interp=False, to_tensor=True)

    def invert(classes):
        return invertd({"pred": classes, "image": prepared["image"]})["pred"]

    full = torch.as_tensor(invert(prediction)).argmax(dim=0)
    assert full.shape == image.shape[1:]                # really back on the original grid
    assert torch.equal(grouped_argmax(prediction, invert, group=8)[0], full)
