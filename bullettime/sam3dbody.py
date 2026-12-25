"""SAM 3D Body (Meta, 2026) in the place of InstantHMR: `python -m bullettime run VIDEO --model sam-3d-body`.

Both return the same MHR body, so everything after it stays the same. SAM 3D Body is the larger and slower one. Nothing of it is in this
repository. Three things have to be on the disk; SAM 3D Body is under Meta's SAM License:

  SAM3D_CODE     a clone of github.com/facebookresearch/sam-3d-body (and DINOV3_CODE: a clone of facebookresearch/dinov3)
  SAM3D_WEIGHTS  model.ckpt from huggingface.co/facebook/sam-3d-body-dinov3 (ask for access there), or the half-precision
                 copy of it, huggingface.co/Comfy-Org/sam-3d-body; model_config.yaml has to be in the same folder
  SAM3D_MHR      mhr_model.pt, from the release assets of github.com/facebookresearch/MHR
"""
from __future__ import annotations

import contextlib
import io
import os
import sys
import warnings
from pathlib import Path

import numpy as np

from .hmr import Camera, Track, add_instanthmr_to_path, pick_person


def from_transformers(W: dict) -> dict:
    """Backbone weights with the names of Hugging Face transformers -> the names of Meta's own DINOv3 code."""
    import torch
    names = {"attention.o_proj": "attn.proj", "layer_scale1.lambda1": "ls1.gamma", "layer_scale2.lambda1": "ls2.gamma",
             "mlp.gate_proj": "mlp.w1", "mlp.up_proj": "mlp.w2", "mlp.down_proj": "mlp.w3", "norm1": "norm1", "norm2": "norm2"}
    stem = {"embeddings.cls_token": "cls_token", "embeddings.register_tokens": "storage_tokens", "embeddings.patch_embeddings.weight": "patch_embed.proj.weight",
            "embeddings.patch_embeddings.bias": "patch_embed.proj.bias", "norm.weight": "norm.weight", "norm.bias": "norm.bias"}
    out = {k: v for k, v in W.items() if not k.startswith(("backbone.", "mhr.", "face_landmarker."))}
    B = {k[len("backbone."):]: v for k, v in W.items() if k.startswith("backbone.")}
    for k, v in B.items():
        if k in stem:
            out["backbone.encoder." + stem[k]] = v
            continue
        _, i, rest = k.split(".", 2)
        if rest == "attention.q_proj.weight":                             # one matrix for query, key and value; the key has no bias
            q, key, val = (B[f"layer.{i}.attention.{x}_proj.weight"] for x in "qkv")
            out[f"backbone.encoder.blocks.{i}.attn.qkv.weight"] = torch.cat([q, key, val])
            b, c = (B[f"layer.{i}.attention.{x}_proj.bias"] for x in "qv")
            out[f"backbone.encoder.blocks.{i}.attn.qkv.bias"] = torch.cat([b, torch.zeros_like(b), c])
            out[f"backbone.encoder.blocks.{i}.attn.qkv.bias_mask"] = torch.cat([torch.ones_like(b), torch.zeros_like(b), torch.ones_like(b)])
        elif "attention.k_proj" in rest or "attention.v_proj" in rest or rest == "attention.q_proj.bias":
            continue
        else:
            name = next(n for n in names if rest.startswith(n))
            out[f"backbone.encoder.blocks.{i}." + names[name] + rest[len(name):]] = v
    return out


class Sam3dBody:
    def __init__(self):
        import torch
        os.environ["MOMENTUM_ENABLED"] = "0"                                # any value switches Meta's optional C++ library off
        code, weights = Path(os.environ["SAM3D_CODE"]), Path(os.environ["SAM3D_WEIGHTS"])
        sys.path.insert(0, str(code))
        hub, local = torch.hub.load, os.environ["DINOV3_CODE"]
        torch.hub.load = lambda repo, name, **k: hub(local, name, **(k | {"source": "local"}))
        try:
            with warnings.catch_warnings(), contextlib.redirect_stdout(io.StringIO()):
                warnings.simplefilter("ignore")
                from sam_3d_body.models.meta_arch import SAM3DBody
                from sam_3d_body.sam_3d_body_estimator import SAM3DBodyEstimator
                from sam_3d_body.utils.config import get_config
                cfg = get_config(str(weights.parent / "model_config.yaml"))
                cfg.defrost()
                cfg.MODEL.MHR_HEAD.MHR_MODEL_PATH = os.environ["SAM3D_MHR"]
                cfg.freeze()
                net = SAM3DBody(cfg)
        finally:
            torch.hub.load = hub
        if weights.suffix == ".safetensors":
            from safetensors.torch import load_file
            W = from_transformers(load_file(str(weights)))
        else:
            W = torch.load(weights, map_location="cpu", weights_only=True)
            W = W.get("state_dict", W)
        missing, unexpected = net.load_state_dict({k: v for k, v in W.items()}, strict=False)
        self.missing = [k for k in missing if ".mhr." not in k and not k.endswith(("mask_token", "rope_embed.periods", "_ori"))]       # not used, or computed by the code
        self.unexpected = list(unexpected)
        if self.missing:
            raise SystemExit(f"these weights do not fit: {len(self.missing)} tensors missing, e.g. {self.missing[:3]}")
        with contextlib.redirect_stdout(io.StringIO()):
            self.net, self.torch = SAM3DBodyEstimator(net.cuda().eval(), cfg), torch

    def many(self, images: list, boxes: np.ndarray, cam: Camera) -> dict[str, np.ndarray]:
        """One person in each of several frames of the same camera, in one go. Body decoder only: it returns the full body with hands, and
        leaves out the second look at each hand that Meta's `full` mode takes."""
        torch, E = self.torch, self.net
        from sam_3d_body.data.utils.prepare_batch import prepare_batch
        K = torch.tensor([[[cam.fx, 0, cam.cx], [0, cam.fy, cam.cy], [0, 0, 1]]], dtype=torch.float32)
        one = [prepare_batch(im, E.transform, np.asarray(b, np.float32)[None], cam_int=K) for im, b in zip(images, boxes)]
        batch = {k: torch.cat([o[k] for o in one], min(1, one[0][k].dim() - 1)).cuda() for k in one[0] if torch.is_tensor(one[0][k])}
        batch["cam_int"], batch["img_ori"] = K.cuda(), one[0]["img_ori"]
        with torch.no_grad():
            E.model._initialize_batch(batch)
            p = E.model.forward_step(batch, decoder_type="body")["mhr"]
        get = lambda k: p[k].float().cpu().numpy().astype(np.float32)                                      # noqa: E731
        return {"mhr": get("mhr_model_params"), "shape": get("shape"), "trans": get("pred_cam_t"), "joints": get("pred_keypoints_3d")[:, :70],
                "joints_2d": get("pred_keypoints_2d")[:, :70]}

    def track(self, images, boxes: np.ndarray, cam: Camera, fps: float, found: np.ndarray | None = None, batch: int = 16) -> Track:
        """images: any iterable of RGB frames, one for each box."""
        parts, held, at = [], [], 0
        for image in images:
            held.append(image)
            if len(held) == batch or at + len(held) == len(boxes):
                parts.append(self.many(held, boxes[at:at + len(held)], cam))
                at, held = at + len(held), []
            if at == len(boxes):
                break
        p = {k: np.concatenate([x[k] for x in parts]) for k in parts[0]}
        return Track(fps, cam, boxes[:at], p["mhr"], p["shape"], p["trans"], p["joints"], p["joints_2d"], np.ones(at, bool) if found is None else found[:at])


class Sam3dBodyEstimator:
    """Same interface as hmr.BodyEstimator, one camera."""

    def __init__(self, detector: str = "medium"):
        add_instanthmr_to_path()                                            # its person detector
        from instanthmr.detector import PersonDetector
        self.detector, self.net = PersonDetector(detector, 0.4, 8), Sam3dBody()

    def run(self, frames, fps: float, cameras: list[Camera], person: tuple[float, float] | None = None) -> list[Track]:
        boxes, found, parts, held = [], [], [], []

        def flush():
            if held:
                parts.append(self.net.many(held, np.stack(boxes[-len(held):]), cameras[0]))
                held.clear()
        for image in frames:
            b = np.asarray(self.detector(image)[0], np.float32).reshape(-1, 4)
            k = pick_person(b, boxes[-1] if boxes else None, person)
            if k is None and not boxes:
                raise SystemExit("no person in the first frame; start later in the video with --span FROM TO")
            boxes.append(b[k] if k is not None else boxes[-1])
            found.append(k is not None)
            held.append(image)
            if len(held) == 16:
                flush()
        flush()
        p = {k: np.concatenate([x[k] for x in parts]) for k in parts[0]}
        return [Track(fps, cameras[0], np.stack(boxes), p["mhr"], p["shape"], p["trans"], p["joints"], p["joints_2d"], np.array(found))]
