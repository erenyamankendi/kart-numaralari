"""Cozumu videonun ayni karesiyle yan yana cizer (yalnizca yerel inceleme icin)."""
import os
import sys

import cv2
import numpy as np
import torch

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import coz_doner as C  # noqa: E402
from el_torch import TorchHand  # noqa: E402

FACE = [((0, 1, 2), 1, (225, 225, 235)), ((0, 1, 2), -1, (120, 200, 120)), ((1, 2, 0), 1, (170, 170, 190)), ((1, 2, 0), -1, (150, 150, 170)), ((0, 2, 1), 1, (190, 190, 200)), ((0, 2, 1), -1, (140, 140, 160))]


def boxtris(R, p, tint):
    out = []
    for (a, b, c), s, col in FACE:
        n = 10 if 2 != a and 2 != b else 10
        g = np.linspace(-1, 1, n + 1)
        for i in range(n):
            for j in range(n if 2 not in (a, b) else 1):
                q = np.zeros((4, 3))
                gb = g if 2 not in (a, b) else np.array([-1, 1])
                if b == 2 or a == 2:
                    m, o = (a, b) if b == 2 else (b, a)
                    q[:, m] = [g[i], g[i + 1], g[i + 1], g[i]]
                    q[:, o] = [-1, -1, 1, 1]
                else:
                    q[:, a] = [g[i], g[i + 1], g[i + 1], g[i]]
                    q[:, b] = [gb[j], gb[j], gb[j + 1], gb[j + 1]]
                q[:, c] = s
                col2 = np.array(col, float) * tint
                if c == 2 and s == 1 and ((q[:, 0].mean() < -.35 and q[:, 1].mean() > .1) or (q[:, 0].mean() > .35 and q[:, 1].mean() < -.1)):
                    col2 = np.array([0, 210, 240.])
                out.append((q * C.H.numpy() @ R.T + p, col2))
    return out


def draw(img, vs, tri, boxes, cam=None):
    proj = cam or (lambda x: C.project(torch.tensor(x)).numpy())
    eye = C.CP
    n = np.cross(vs[tri[:, 1]] - vs[tri[:, 0]], vs[tri[:, 2]] - vs[tri[:, 0]])
    n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
    ce = vs[tri].mean(1)
    dep = (ce - eye) @ C.CR[2]
    front = ((ce - eye) * n).sum(1) < 0
    sh = np.clip(.45 + .55 * n @ np.array([.2, .3, .93]), .15, 1)
    p2 = proj(vs)
    items = [(d, p2[t], np.array([130, 150, 215]) * s) for d, t, s, f in zip(dep, tri, sh, front) if f]
    for q, col in boxes:
        items.append((((q.mean(0) - eye) @ C.CR[2]), proj(q), col))
    items.sort(key=lambda a: -a[0])
    for _, q, col in items:
        cv2.fillConvexPoly(img, np.round(q * 16).astype(int), tuple(float(c) for c in col), cv2.LINE_AA, 4)
    return img


if __name__ == "__main__":
    z = np.load(C.OUT)
    h = TorchHand("Sag", 0)
    remap = -np.ones(h.idx.max() + 1, int)
    from glb import Glb, Hand
    H = Hand(Glb("eller.glb"), "Sag")
    remap[h.idx] = np.arange(len(h.idx))
    tri = H.tri[(H.tri <= h.idx.max()).all(1)]
    tri = remap[tri]
    tri = tri[(tri >= 0).all(1)]
    F = np.load(os.path.join(C.ROOT, "indirilen", "kesme2", "ham.npy"), mmap_mode="r")
    ks = [int(a) for a in sys.argv[2:]] or [966, 974, 983, 993, 997, 1001, 1005, 1007, 1009, 1011, 1013, 1015, 1017, 1019, 1021, 1025, 1031, 1039, 1041, 1043, 1047, 1055]
    idx = [C.at(k) for k in ks]
    B = {n[2:]: torch.tensor(z[n][idx]) for n in z.files if n.startswith("M_")}
    vs = h.skin(B).numpy()
    ims = []
    for n, (k, i) in enumerate(zip(ks, idx)):
        img = draw(np.full((850, 478, 3), 40, np.uint8), vs[n], tri, boxtris(z["RA"][i], z["pA"][i], 1) + boxtris(z["RB"][i], z["pB"][i], .8))
        f = np.array(F[k])
        im = np.hstack([f[190:640], img[190:640]])
        cv2.putText(im, str(k), (5, 25), 0, .8, (0, 0, 255), 2)
        ims.append(im)
    while len(ims) % 2:
        ims.append(ims[-1] * 0)
    rows = [np.hstack(ims[j:j + 2]) for j in range(0, len(ims), 2)]
    for j in range(0, len(rows), 4):
        cv2.imwrite(f"{sys.argv[1]}{j // 4}.jpg", np.vstack(rows[j:j + 4]), [1, 88])
