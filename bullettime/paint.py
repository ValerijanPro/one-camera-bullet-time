"""Colour for the parts of the body that the camera cannot see right now but saw at another moment of the clip."""
from __future__ import annotations

import cv2
import numpy as np


def visible(uv: np.ndarray, z: np.ndarray, cell: float) -> np.ndarray:
    """Which vertices are in front: a coarse depth buffer with one cell per `cell` pixels."""
    q = np.floor(uv / cell).astype(int)
    q -= q.min(0)
    w, h = q.max(0) + 1
    depth = np.full((h, w), np.inf, np.float32)
    np.minimum.at(depth, (q[:, 1], q[:, 0]), z)
    depth = cv2.erode(np.where(np.isfinite(depth), depth, 1e3).astype(np.float32), np.ones((3, 3), np.uint8))
    return z < depth[q[:, 1], q[:, 0]] + 0.05


def normals(V: np.ndarray, faces: np.ndarray) -> np.ndarray:
    n = np.zeros_like(V)
    f = np.cross(V[faces[:, 1]] - V[faces[:, 0]], V[faces[:, 2]] - V[faces[:, 0]])
    for i in range(3):
        np.add.at(n, faces[:, i], f)
    return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)


class Paint:
    """Collects one colour sample per vertex and frame; the result is a weighted median, so hair or a ball that crosses the body for
    a few frames does not stick to it. A sample that looks like the empty scene behind it hardly counts: the mesh is never exactly the
    athlete, and near hands and feet it often lies on the wall."""

    def __init__(self, faces: np.ndarray):
        self.faces, self.colours, self.weights, self.where, self.rim = faces, [], [], [], []
        self.images, self.solid, self.uv = [], [], []

    def add(self, image: np.ndarray, V: np.ndarray, uv: np.ndarray, silhouette: np.ndarray) -> None:
        """image: RGB; V: vertices in camera axes; uv: their pixels in `image`; silhouette: the body in `image`, 1, and 2 well
        inside its outline."""
        h, w = image.shape[:2]
        tall = np.ptp(uv[:, 1])
        facing = (normals(V, self.faces) * -V / np.linalg.norm(V, axis=1, keepdims=True)).sum(1)
        if np.median(facing[visible(uv, V[:, 2], tall / 110)]) < 0:                # the mesh may wind the other way round
            facing = -facing
        px = np.round(uv).astype(int)
        inside = (px[:, 0] >= 0) & (px[:, 1] >= 0) & (px[:, 0] < w) & (px[:, 1] < h)
        px = np.clip(px, 0, [w - 1, h - 1])
        ok = inside & visible(uv, V[:, 2], tall / 110) & (silhouette[px[:, 1], px[:, 0]] > 0)
        self.images.append(image)
        self.solid.append(silhouette)
        self.uv.append(uv.astype(np.float32))
        self.colours.append(image[px[:, 1], px[:, 0]])
        self.where.append(px.astype(np.int16))
        self.rim.append(silhouette[px[:, 1], px[:, 0]] < 2)
        self.weights.append(np.where(ok, np.clip((facing - 0.2) / 0.6, 0, 1), 0).astype(np.float32))

    def result(self, plate: np.ndarray, enough: float = 0.5) -> np.ndarray:
        """plate: the scene without the athlete. (V, 4) uint8: colour, and how sure it is (0: the camera never had a good look)."""
        C, W, rim = np.stack(self.colours), np.stack(self.weights), np.stack(self.rim)
        behind = np.stack([plate[q[:, 1], q[:, 0]] for q in self.where])
        differs = np.abs(C.astype(np.int16) - behind).max(-1) / 255
        W = W * np.where(rim, np.clip((differs - 0.12) / 0.10, 0, 1), np.clip((differs - 0.05) / 0.08, 0.02, 1))
        total = W.sum(0)
        out = np.zeros((C.shape[1], 4), np.float32)
        for c in range(3):
            order = np.argsort(C[..., c], axis=0)
            cum = np.take_along_axis(W, order, 0).cumsum(0)
            k = (cum >= total / 2).argmax(0)
            out[:, c] = np.take_along_axis(np.take_along_axis(C[..., c], order, 0), k[None], 0)[0]
        out[:, 3] = np.clip(total / enough, 0, 1)
        e = np.concatenate([self.faces[:, [0, 1]], self.faces[:, [1, 2]], self.faces[:, [2, 0]]])
        e = np.concatenate([e, e[:, ::-1]])
        for _ in range(2):                                                       # blend with the neighbours, sure ones count more
            s, n = out[:, :3] * out[:, 3:], out[:, 3].copy()
            a, m = s * 2, n * 2
            np.add.at(a, e[:, 0], s[e[:, 1]] / 3)
            np.add.at(m, e[:, 0], n[e[:, 1]] / 3)
            out[:, :3] = a / np.maximum(m, 1e-6)[:, None]
        return np.round(np.clip(out * [1, 1, 1, 255], 0, 255)).astype(np.uint8)

    def views(self, plate: np.ndarray, most: int = 4, height: int = 1024) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """One colour per vertex blurs a number on a shirt. So the body also keeps the pictures of a few sharp frames that together show
        as much of it as possible. Returns the pictures side by side, (V, 2 * most) uint16 texture coordinates of every vertex in each,
        and (V, most) uint8: how much each picture counts there."""
        W, rim, uv = np.stack(self.weights), np.stack(self.rim), np.stack(self.uv)
        behind = np.stack([plate[q[:, 1], q[:, 0]] for q in self.where])
        differs = np.abs(np.stack(self.colours).astype(np.int16) - behind).max(-1) / 255
        W = W * np.where(rim, np.clip((differs - 0.12) / 0.10, 0, 1), 1)
        there = ((differs > 0.1) & (W > 0)).sum(1) / np.maximum((W > 0).sum(1), 1)                     # is the mesh on the athlete at all?
        tall = np.median(np.ptp(uv[..., 1], axis=1))
        blur = np.linalg.norm(np.gradient(uv, axis=0), axis=-1) / tall if len(uv) > 1 else np.zeros(W.shape)
        S = (W * np.clip(there / 0.3, 0, 1)[:, None] / (1 + (blur / 0.03) ** 2)).astype(np.float32)
        e = np.concatenate([self.faces[:, [0, 1]], self.faces[:, [1, 2]], self.faces[:, [2, 0]]])
        e = np.concatenate([e, e[:, ::-1]])
        V = S.shape[1]
        near = np.bincount(e[:, 0], minlength=V) + 1.0

        def smooth(x, n):
            for _ in range(n):
                x = (x + np.bincount(e[:, 0], x[e[:, 1]], V)) / near
            return x
        best, chosen = np.zeros(V, np.float32), []
        for _ in range(most):                                                    # greedy: the frame that adds most to what we have
            gain = np.maximum(S - best, 0).sum(1)
            t = int(gain.argmax())
            if gain[t] < 0.02 * V:
                break
            chosen.append(t)
            best = np.maximum(best, S[t])
        coords, weight = np.zeros((V, most, 2), np.float32), np.zeros((V, most), np.float32)
        if not chosen:
            return np.zeros((16, 16, 3), np.uint8), coords.reshape(V, -1).astype("<u2"), weight.astype(np.uint8)
        size = plate.shape[1::-1]
        boxes = [(np.clip(uv[t].min(0) - 8, 0, size).astype(int), np.clip(uv[t].max(0) + 9, 1, size).astype(int)) for t in chosen]
        k = min(1.0, height / max(b[1] - a[1] for a, b in boxes))
        cells = [np.maximum(np.round((b - a) * k).astype(int), 1) for a, b in boxes]
        sheet, left = np.zeros((max(c[1] for c in cells), sum(c[0] for c in cells), 3), np.uint8), 0
        for i, (t, (a, b), (cw, ch)) in enumerate(zip(chosen, boxes, cells)):
            cut = np.s_[a[1]:b[1], a[0]:b[0]]
            image, solid = self.images[t][cut], self.solid[t][cut]
            differs = np.abs(image.astype(np.int16) - plate[cut]).max(-1) > 25
            body = (solid == 2) | ((solid > 0) & differs)
            if body.any():                                                       # around the body: its own nearest colour, not the wall's
                _, label = cv2.distanceTransformWithLabels((~body).astype(np.uint8), cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL)
                source = np.zeros(label.max() + 1, np.int64)
                source[label[body]] = np.flatnonzero(body)
                image = image.reshape(-1, 3)[source[label]]
            sheet[:ch, left:left + cw] = cv2.resize(image, (int(cw), int(ch)), interpolation=cv2.INTER_AREA)
            p = np.clip((uv[t] - a) * k, 0.5, [cw - 0.5, ch - 0.5])
            coords[:, i] = (p + [left, 0]) / [sheet.shape[1], sheet.shape[0]]
            seen = np.clip((smooth((W[t] > 0.02).astype(np.float32), 2) - 0.5) / 0.4, 0, 1)
            weight[:, i] = seen * np.maximum(smooth(S[t], 30), 1e-3) ** 10       # neighbours agree on the picture, so seams stay few and soft
            left += cw
        total = weight.sum(1)
        sure = np.clip((smooth(best, 2) - 0.08) / 0.2, 0, 1) * (total > 0)
        weight = weight / np.maximum(total, 1e-30)[:, None] * sure[:, None]
        return sheet, np.round(coords * 65535).astype("<u2").reshape(V, -1), np.round(weight * 255).astype(np.uint8)
