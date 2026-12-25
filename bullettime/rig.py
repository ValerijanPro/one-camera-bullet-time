"""The MHR body as a rig: bones per frame + one rest mesh, so a browser can skin the whole clip on the GPU.

InstantHMR ships its body model as an ONNX graph that goes straight from parameters to 18,439 posed vertices. Sending
those for every frame would cost ~220 kB a frame. The same graph computes, on the way, 127 bone transforms and the
unposed body; this module exposes both. A frame then costs 127 x 8 numbers (~2 kB) and the mesh is sent once.

Body model: Meta's Momentum Human Rig (MHR), Apache-2.0, arXiv:2511.15586.
"""
from __future__ import annotations

import base64
from pathlib import Path

import numpy as np

N_BONES = 127
CM_TO_CAM = np.array([0.01, -0.01, -0.01], np.float32)      # MHR: cm, y up, z back -> metres, y down, z forward


class Rig:
    def __init__(self, body_onnx: str | Path | None = None, threads: int = 0):
        import onnx
        import onnxruntime as ort
        from onnx import TensorProto, helper, numpy_helper

        if body_onnx is None:
            from .hmr import add_instanthmr_to_path
            add_instanthmr_to_path()
            from instanthmr.models import BODY, _download
            body_onnx = _download(BODY)
        model = onnx.load(str(body_onnx))
        graph = model.graph
        constants = {n.output[0]: n for n in graph.node if n.op_type == "Constant"}
        value = lambda name: numpy_helper.to_array(constants[name].attribute[0].t)             # noqa: E731
        size = lambda name: tuple(constants[name].attribute[0].t.dims) if name in constants else ()  # noqa: E731

        # recognise the two tensors by the shapes of the constants they meet, not by their auto-generated names
        rest = next(n for n in graph.node if n.op_type == "Add" and (18439, 3) in map(size, n.input)).output[0]
        gather = next(n for n in graph.node if n.op_type == "Gather" and size(n.input[1]) == (18439 * 4,))
        weights = next(i for n in graph.node if n.op_type == "Mul" for i in n.input if size(i) == (18439, 4, 1))
        self.skin_joint = value(gather.input[1]).reshape(-1, 4).astype(np.uint8)
        self.skin_weight = value(weights)[..., 0].astype(np.float32)
        self.names = {"bones": gather.input[0], "rest": rest}
        for name in self.names.values():
            graph.output.append(helper.make_tensor_value_info(name, TensorProto.FLOAT, None))

        ort.set_default_logger_severity(3)
        options = ort.SessionOptions()
        options.intra_op_num_threads = threads                          # 0: all cores
        self.session = ort.InferenceSession(model.SerializeToString(), options, providers=["CPUExecutionProvider"])
        meta = self.session.get_modelmeta().custom_metadata_map
        self.faces = np.frombuffer(base64.b64decode(meta["mesh_faces"]), "<i4").reshape(-1, 3)

    def __call__(self, mhr: np.ndarray, shape: np.ndarray, vertices: bool = False, batch: int = 64) -> dict[str, np.ndarray]:
        """mhr (T, 204), shape (45,) or (T, 45) -> joints (T, 70, 3); bones (T, 127, 8) = t, quaternion xyzw, scale."""
        mhr = np.asarray(mhr, np.float32)
        shape = np.broadcast_to(np.asarray(shape, np.float32), (len(mhr), 45))
        want = {"joints": "joints_3d", "bones": self.names["bones"]} | ({"vertices": "vertices"} if vertices else {})
        parts = [self.session.run(list(want.values()), {"mhr_params": mhr[i:i + batch], "shape_params": shape[i:i + batch]})
                 for i in range(0, len(mhr), batch)]
        out = {k: np.concatenate([p[j] for p in parts]) for j, k in enumerate(want)}
        q = out["bones"][..., 3:7]
        out["bones"][..., 3:7] = q / np.linalg.norm(q, axis=-1, keepdims=True)
        return out

    def rest(self, shape: np.ndarray) -> np.ndarray:
        """The unposed body of one person, MHR units (cm, y up)."""
        return self.session.run([self.names["rest"]], {"mhr_params": np.zeros((1, 204), np.float32),
                                                       "shape_params": np.asarray(shape, np.float32)[None]})[0][0]

    def skin(self, bones: np.ndarray, rest: np.ndarray) -> np.ndarray:
        """Linear blend skinning of one frame in numpy; the viewer's shader does exactly this. Camera axes, metres."""
        b = bones[self.skin_joint]                                     # (V, 4, 8)
        t, q, s = b[..., :3], b[..., 3:7], b[..., 7:]
        v = s * rest[:, None]
        u = 2 * np.cross(q[..., :3], v)
        p = t + v + q[..., 3:] * u + np.cross(q[..., :3], u)
        return (p * self.skin_weight[..., None]).sum(1) * CM_TO_CAM
