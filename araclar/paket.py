"""Iki yari birbirinin icine giriyorsa ayirir: python araclar/paket.py doner [--olc]

Derinlik kose noktalarindan olculur; duzeltme en kisa yoldan, zamana yumusakca yayilarak iki yariya bolunur.
"""
import os
import sys

import numpy as np
from scipy.ndimage import gaussian_filter1d, maximum_filter1d
from scipy.spatial.transform import Rotation as Ro

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from glb import ROOT  # noqa: E402
from kur import T  # noqa: E402

KAPANIS = {"doner": 3.2}.get(sys.argv[1], 99)
H = np.array([.44, .315, 13 * T])
g = np.array([(a, b, c) for a in np.linspace(-1, 1, 17) for b in np.linspace(-1, 1, 13) for c in (-1, 0, 1)]) * H


def overlap(k):
    """Her karede (derinlik, B'nin itilecegi yon)"""
    out = np.zeros(len(k)), np.zeros((len(k), 3))
    for i, q in enumerate(k):
        P = [(q[a:a + 26, :3].mean(0), Ro.from_quat(q[a + 13, 4:]).as_matrix()) for a in (0, 26)]
        for me, ot, sg in ((0, 1, 1), (1, 0, -1)):
            v = (P[me][0] + g @ P[me][1].T - P[ot][0]) @ P[ot][1]
            d = H - abs(v)
            if me == 0 and i / 60 > KAPANIS:                  # Kapanirken alt yari hep ustte kalir: yalniz yukari itilir
                ic = (d[:, :2] > 0).all(1) & (v[:, 2] > -.12) & (d[:, 0] > .02)
                m = (H[2] - v[ic, 2]).max() if ic.any() else 0
                if m > out[0][i]:
                    out[0][i], out[1][i] = m, P[1][1][:, 2]
                continue
            j = d.min(1).argmax()
            m = d[j].min()
            if m > out[0][i]:
                a = d[j].argmin()
                out[0][i], out[1][i] = m, sg * np.sign(v[j, a]) * P[ot][1][:, a]
    return out


name = sys.argv[1]
path = os.path.join(ROOT, "blender", "cozum", name + ".npz")
z = dict(np.load(path))
k = z["kart"].astype(float)
for it in range(1 if "--olc" in sys.argv else 6):
    d, n = overlap(k)
    print(name, it, f"en derin {d.max() * 100:.1f} mm (t={d.argmax() / 60:.2f}), 1 mm ustu {np.sum(d > .01)} kare")
    if d.max() < .008:
        break
    m = gaussian_filter1d(maximum_filter1d(np.where(d > .006, d - .003, 0), 5), 2.)
    dirs = gaussian_filter1d(n * np.maximum(d, 1e-6)[:, None], 3., axis=0)
    dirs /= np.linalg.norm(dirs, axis=1, keepdims=True) + 1e-9
    k[:, :26, :3] += (dirs * m[:, None] * .5)[:, None]
    k[:, 26:, :3] -= (dirs * m[:, None] * .5)[:, None]
if "--olc" not in sys.argv:
    z["kart"] = k.astype("f4")
    np.savez_compressed(path, **z)
