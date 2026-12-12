"""MuscleMap wholebody adapter (MIT licence), run in memory with MONAI. GPU if available, else CPU."""

import sys
from pathlib import Path

import numpy as np
from scipy import ndimage

LPS_TO_RAS = np.diag([-1.0, -1.0, 1.0, 1.0])
BODY_THRESHOLD = 0.12       # fraction of the slice's 99th percentile that separates body from background


def _to_nifti(volume, scale):
    """Volume → (array x,y,z, RAS affine) with the in-plane pixel size multiplied by `scale`."""
    affine = np.eye(4)
    affine[:3, :3] = np.reshape(volume.direction, (3, 3)) @ np.diag(volume.spacing_mm)
    affine[:3, 3] = volume.origin_mm
    affine[:3, :2] *= scale          # the image is not resampled: only the pixel size the model sees
    return np.ascontiguousarray(volume.data.transpose(2, 1, 0)), LPS_TO_RAS @ affine


def _remove_background(data_xyz):
    """Zero everything outside the body, so intensity normalisation only sees the body."""
    out = data_xyz.copy()
    for z in range(out.shape[2]):
        image = out[..., z]
        positive = image[image > 0]
        if positive.size:
            body = ndimage.binary_opening(image > BODY_THRESHOLD * np.percentile(positive, 99), iterations=2)
            image[~ndimage.binary_fill_holes(body)] = 0
    return out


class MuscleMapSegmenter:
    def __init__(self, musclemap_dir, version="latest", overlap=0.9):
        import torch
        from monai.inferers import SliceInferer
        from monai.networks.layers import Norm
        from monai.networks.nets import UNet
        from monai.transforms import (AsDiscreted, Compose, CropForegroundd, EnsureTyped, Invertd,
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
        self.post = Compose([
            Invertd(keys="pred", transform=self.pre, orig_keys="image", nearest_interp=False,
                    to_tensor=True, device=torch.device("cpu")),
            AsDiscreted(keys="pred", argmax=True),
            mm_util.SqueezeTransform(keys=["pred"]),
            mm_util.RemapLabels(keys=["pred"], id_map=to_original),
        ])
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
        labels = self.post({"pred": prediction[0], "image": prepared["image"]})["pred"]
        labels = self.mm_util.connected_chunks(labels.cpu().numpy().astype(np.int16))
        return labels.transpose(2, 1, 0)       # back to (z, y, x), the Volume grid
