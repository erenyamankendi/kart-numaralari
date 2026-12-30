"""Son rotus: denetimin buldugu kusurlu karelerde eklemleri birkac derece oynatip karti etten cikarir.

  python araclar/ince.py yay:Sag:1.08-1.26   bu arada 6 mm'den yakin parmak uclari karta degdirilir (acik kalan tutus)
  python araclar/ince.py doner renk     (once coz_doner.py / numara_coz.py, sonra bu, sonra yap.sh)

Kartlara dokunmaz. Bir parmak karta degiyorsa degmeye devam eder. Degisim zamanda yumusaktir.
"""
import os
import sys

import numpy as np
import torch
from scipy.spatial import cKDTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from denetim import Trick  # noqa: E402
from el_torch import TorchHand, axis  # noqa: E402
from glb import ROOT  # noqa: E402
from kur import KEMIK  # noqa: E402

HEDEF, PAY = .024, 11                     # Izin verilen gomulme (2,4 mm) ve pencerenin iki yanina eklenen kare
UST = [0 if b == 0 or KEMIK[b][-1] == "1" else b - 1 for b in range(len(KEMIK))]


def chain(M, d):
    """M (kare, 16, 4, 4) iskeletine d (kare, 16, 3) eklem donmesi ekler (yerel x, y, z)."""
    out = {0: M[:, 0]}
    for b in range(1, len(KEMIK)):
        loc = torch.linalg.inv(M[:, UST[b]]) @ M[:, b]
        r = torch.eye(4).repeat(len(M), 1, 1)
        r[:, :3, :3] = axis(d[:, b, 0], "x") @ axis(d[:, b, 2], "z") @ axis(d[:, b, 1], "y")
        out[b] = out[UST[b]] @ loc @ r
    return torch.stack([out[b] for b in range(len(KEMIK))], 1)


def polish(name, tut=None, steps=130):
    path = os.path.join(ROOT, "blender", "cozum", name + ".npz")
    z = dict(np.load(path))
    tr = Trick(name)
    n = len(tr.t)
    pts = np.stack([tr.points(k)[0] for k in range(n)]).reshape(n, 52, -1, 3)
    for side in ("Sag", "Sol"):
        h = TorchHand(side, 0)
        M = torch.tensor(z[side])
        with torch.no_grad():
            B0 = {b: M[:, i] for i, b in enumerate(KEMIK)}
            B0["kol"] = B0["el"] @ (h.inv["el"] @ h.rest["kol"])
        # Kusurlu kareler
        bad, near, want, used = [], [], [], np.zeros(len(h.co), bool)
        for k in range(n):
            with torch.no_grad():
                v, no = [q.numpy()[0] for q in h.skin({b: m[k:k + 1] for b, m in B0.items()}, True)]
            P = pts[k].reshape(-1, 3)
            d, i = cKDTree(v).query(P)
            s = ((P - v[i]) * no[i]).sum(1)
            near.append(np.flatnonzero(d < .1))
            deg = (s < 0) & (d < .2)
            if np.where(deg, d, 0).max() > .034:
                bad.append(k)
            tp = cKDTree(P)
            dv, _ = tp.query(v, distance_upper_bound=.09)
            used |= np.isfinite(dv)
            zorla = tut and tut[0] == side and tut[1] <= tr.t[k] <= tut[2]
            if zorla:
                bad.append(k)
            want.append({q for q in set(h.part[dv < .06]) if zorla and q[-1] == "3"} | {q for q in set(h.part[dv < .022]) if q != "el"})
        if not bad:
            continue
        # Yalniz karta yakin deri hesaplanir
        ix = np.flatnonzero(used)
        h.co, h.no, h.W, h.part = h.co[ix], h.no[ix], h.W[ix], h.part[ix]
        w = np.zeros(n)
        for k in bad:
            w = np.maximum(w, np.clip(1 - (abs(np.arange(n) - k) - 3) / PAY, 0, 1))
        fr = np.flatnonzero(w > 0)
        ww = torch.tensor(w[fr] ** 2 * (3 - 2 * w[fr]))[:, None, None]
        free = torch.zeros(16, 3)
        for b, q in enumerate(KEMIK):
            if b:
                free[b] = torch.tensor([1., 1., 1.] if q == "bas1" else [1., 0, 1.] if q[-1] == "1" else [1., 0, 0])
        x = torch.zeros(len(fr), 16, 3, requires_grad=True)
        opt = torch.optim.Adam([x], lr=.006)
        run = torch.tensor(np.diff(fr) == 1)
        parts = {q: torch.tensor(np.flatnonzero(h.part == q)) for q in KEMIK}
        for it in range(steps):
            for g in opt.param_groups:
                g["lr"] = .006 * (1 - .9 * it / steps)
            opt.zero_grad()
            d = x * ww * free
            m = chain(M[fr], d)
            B = {b: m[:, i] for i, b in enumerate(KEMIK)}
            B["kol"] = B0["kol"][fr]
            v, no = h.skin(B, True)
            deep = touch = 0.
            worst = 0.
            for j, k in enumerate(fr):
                P = pts[k].reshape(-1, 3)[near[k]]
                if not len(P):
                    continue
                vv = v[j].detach().numpy()
                dist, i = cKDTree(vv).query(P)
                i = torch.tensor(i)
                e = torch.tensor(P) - v[j][i]
                s = (e * no[j][i]).sum(-1)
                L = e.norm(dim=-1)
                ic = (s < 0) & (L < .2)
                deep = deep + (torch.relu(L - HEDEF)[ic] ** 2).sum()
                if ic.any():
                    worst = max(worst, float(L[ic].detach().max()))
                tree = cKDTree(P)
                for q in want[k]:
                    pt = parts[q]
                    if not len(pt):
                        continue
                    dd, ii = tree.query(vv[pt.numpy()])
                    a = int(dd.argmin())
                    touch = touch + torch.relu((v[j][pt[a]] - torch.tensor(P[ii[a]])).norm() - .012) ** 2
            vel = (d[1:] - d[:-1])[run]
            ac = (d[2:] - 2 * d[1:-1] + d[:-2])[run[1:] & run[:-1]]
            loss = deep * 15000 + touch * 6000 + (d ** 2).sum() * .15 + (vel ** 2).sum() * 6 + (ac ** 2).sum() * 60
            loss.backward()
            opt.step()
        with torch.no_grad():
            z[side][fr] = chain(M[fr], x * ww * free).numpy()
        print(f"{name} {side}: {len(ix)} nokta, {len(fr)} kare icinden {len(bad)} kare duzeltildi, en derin {worst * 100:.1f} mm, en cok {np.degrees(float(d.abs().max())):.0f} derece", flush=True)
    np.savez_compressed(path, **z)


for a in sys.argv[1:]:
    ad, *q = a.split(":")
    polish(ad, (q[0], *map(float, q[1].split("-"))) if q else None)
