"""MuscleMap wholebody adapter (MIT licence), run in memory with MONAI. GPU if available, else CPU."""

import sys
from pathlib import Path

import numpy as np

from muscledecode.imaging import body_mask

LPS_TO_RAS = np.diag([-1.0, -1.0, 1.0, 1.0])
CLASS_GROUP = 8      # classes resampled back at once: all of them together do not fit in an 8 GB GPU


def _to_nifti(volume, scale):
    """Volume → (array x,y,z, RAS affine) with the in-plane pixel size multiplied by `scale`."""
    affine = np.eye(4)
    affine[:3, :3] = np.reshape(volume.direction, (3, 3)) @ np.diag(volume.spacing_mm)
    affine[:3, 3] = volume.origin_mm
    affine[:3, :2] *= scale          # the image is not resampled: only the pixel size the model sees
    return np.ascontiguousarray(volume.data.transpose(2, 1, 0)), LPS_TO_RAS @ affine


def grouped_argmax(prediction, invert, group=CLASS_GROUP):
    """argmax over classes of invert(prediction), inverting `group` classes at a time.

    Same labels as inverting every class and taking the argmax (each class is resampled on its own;
    ties keep the lowest class, like argmax), with a fraction of the memory. Returns (1, x, y, z).
    """
    import torch

    best = label = None
    for start in range(0, prediction.shape[0], group):
        value, index = torch.as_tensor(invert(prediction[start:start + group])).max(dim=0)
        if best is None:
            best, label = value, index
        else:
            better = value > best
            best, label = torch.where(better, value, best), torch.where(better, index + start, label)
    return label[None]


def _remove_background(data_xyz):
    """Zero everything outside the body, so intensity normalisation only sees the body."""
    out = data_xyz.copy()
    for z in range(out.shape[2]):
        out[..., z][~body_mask(out[..., z])] = 0
    return out


class MuscleMapSegmenter:
    def __init__(self, musclemap_dir, version="latest", overlap=0.9):
        import torch
        from monai.inferers import SliceInferer
        from monai.networks.layers import Norm
        from monai.networks.nets import UNet
        from monai.transforms import (Compose, CropForegroundd, EnsureTyped, Invertd,
                                      NormalizeIntensityd, Orientationd, SpatialPadd, Spacingd)

        sys.path.insert(0, str(Path(musclemap_dir) / "scripts"))
        import mm_util  # from the MuscleMap repository

        self.torch, self.mm_util = torch, mm_util
        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        model_path, config_path = mm_util.get_model_and_config_paths("wholebody", None, version)
        config = mm_util.load_model_config(config_path)
        params, arch = config["parameters"], config["model"]
        self.name = f"MuscleMap wholebody {arch.get('version', version)}"

        original = sorted({int(label["value"]) for label in config["labels"]})
        to_original = {0: 0, **{i: v for i, v in enumerate(original, start=1)}}   # model output → label value

        self.pre = Compose([
            Orientationd(keys=["image"], axcodes="RAS"),
            Spacingd(keys=["image"], pixdim=tuple(params["pix_dim"]), mode="bilinear"),
            NormalizeIntensityd(keys=["image"], nonzero=True),
            CropForegroundd(keys=["image"], source_key="image", margin=20),
            SpatialPadd(keys=["image"], spatial_size=(256, 256, 1), method="end", mode="constant"),
            EnsureTyped(keys=["image"]),
        ])
        self.invert = Invertd(keys="pred", transform=self.pre, orig_keys="image", nearest_interp=False,
                              to_tensor=True, device=torch.device("cpu"))
        self.remap = Compose([mm_util.SqueezeTransform(keys=["pred"]),
                              mm_util.RemapLabels(keys=["pred"], id_map=to_original)])
        model = UNet(spatial_dims=arch["spatial_dims"], in_channels=arch["in_channels"],
                     out_channels=arch["out_channels"], channels=arch["channels"], act=arch["act"],
                     strides=arch["strides"], num_res_units=arch["num_res_units"],
                     norm={"instance": Norm.INSTANCE}[arch["norm"]])
        model.load_state_dict(torch.load(model_path, map_location="cpu", weights_only=True))
        self.model = model.to(self.device).eval()
        self.inferer = SliceInferer(roi_size=tuple(params["roi_size"]), spatial_dim=2, mode="gaussian",
                                    sw_batch_size=params["spatial_window_batch_size"], overlap=overlap)

    def segment(self, volume, scale):
        from monai.data import MetaTensor

        data_xyz, affine = _to_nifti(volume, scale)
        image = MetaTensor(self.torch.from_numpy(_remove_background(data_xyz)[None]),
                           affine=self.torch.as_tensor(affine))
        prepared = self.pre({"image": image})
        with self.torch.inference_mode():
            prediction = self.inferer(prepared["image"].float()[None].to(self.device), self.model)

        def invert(classes):
            return self.invert({"pred": classes, "image": prepared["image"]})["pred"]

        labels = self.remap({"pred": grouped_argmax(prediction[0], invert)})["pred"]
        labels = self.mm_util.connected_chunks(labels.cpu().numpy().astype(np.int16))
        return labels.transpose(2, 1, 0)       # back to (z, y, x), the Volume grid
