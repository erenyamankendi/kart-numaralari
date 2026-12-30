"""Turevlenebilir el: eklem acilarindan deri. Bir kare = bilek yeri, bilek dondurmesi, 20 eklem acisi."""
import os
import sys

import numpy as np
import torch

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from glb import G2B, Glb, Hand  # noqa: E402

torch.set_default_dtype(torch.float64)
PARMAK = ("isaret", "orta", "yuzuk", "serce", "bas")
# Aci sinirlari (derece): kok bukme, kok yana acma, orta eklem, uc eklem. Basparmakta: bukme, acma, kendi ekseninde donme, orta, uc.
SINIR = {"isaret": ((-25, 85), (-16, 18), (-8, 100), (-10, 65)), "orta": ((-25, 88), (-13, 13), (-8, 100), (-10, 65)),
         "yuzuk": ((-25, 88), (-14, 14), (-8, 100), (-10, 65)), "serce": ((-25, 88), (-18, 22), (-8, 95), (-10, 65)),
         "bas": ((-32, 38), (-30, 38), (-28, 28), (-12, 50), (-22, 70))}
LO = torch.tensor([np.radians(a) for f in PARMAK for a, _ in SINIR[f]])
HI = torch.tensor([np.radians(b) for f in PARMAK for _, b in SINIR[f]])
NA = len(LO)                 # 21 aci


def rot6(x):
    a = torch.nn.functional.normalize(x[..., :3], dim=-1)
    b = x[..., 3:] - (a * x[..., 3:]).sum(-1, keepdim=True) * a
    b = torch.nn.functional.normalize(b, dim=-1)
    return torch.stack([a, b, torch.linalg.cross(a, b)], -1)


def axis(a, k):
    c, s, o, z = torch.cos(a), torch.sin(a), torch.ones_like(a), torch.zeros_like(a)
    m = {"x": [o, z, z, z, c, -s, z, s, c], "y": [c, z, s, z, o, z, -s, z, c], "z": [c, -s, z, s, c, z, z, z, o]}[k]
    return torch.stack(m, -1).reshape(*a.shape, 3, 3)


class TorchHand:
    def __init__(self, side="Sag", voxel=.05):
        h = Hand(Glb("eller.glb"), side)
        self.side = side
        b = np.eye(4)
        b[:3, :3] = G2B
        rest = {n: b @ np.linalg.inv(m) for n, m in zip(h.names, h.ibm)}          # kemik -> dunya (dinlenme, Blender ekseni)
        self.rest = {n: torch.tensor(m) for n, m in rest.items()}
        self.inv = {n: torch.tensor(np.linalg.inv(m)) for n, m in rest.items()}
        co, no = h.co @ G2B.T, h.no @ G2B.T
        keep = np.char.startswith(h.part, "kol") == False                         # noqa: E712
        keep &= co[:, 1] > -.12
        idx = np.flatnonzero(keep)
        if voxel:
            _, first = np.unique(np.floor(co[idx] / voxel).astype(int), axis=0, return_index=True)
            idx = idx[np.sort(first)]
        self.idx, self.part = idx, h.part[idx]
        self.co, self.no = torch.tensor(co[idx]), torch.tensor(no[idx])
        self.names = h.names
        W = np.zeros((len(idx), len(h.names)))
        for k in range(4):
            np.add.at(W, (np.arange(len(idx)), h.wi[idx, k]), h.w[idx, k])
        self.W = torch.tensor(W)
        self.len3 = {f: float(np.linalg.norm(rest[f + "3"][:3, 3] - rest[f + "2"][:3, 3])) for f in PARMAK}
        s = 1 if side == "Sag" else -1
        self.s = s
        self.tiplen = {"isaret": .262, "orta": .259, "yuzuk": .269, "serce": .211, "bas": .258}
        self.offs = []
        # Avuc tarafi: kemik -z yonune bakan deri
        side_ = np.zeros(len(idx))
        for f in PARMAK:
            for i in "123":
                m = self.part == f + i
                side_[m] = no[idx][m] @ rest[f + i][:3, 2]
        m = self.part == "el"
        side_[m] = no[idx][m][:, 2]
        self.palmar = side_ < .35

    def bones(self, p, r6, a):
        """Kemiklerin dunya matrisleri: {ad: (..., 4, 4)}"""
        R = rot6(r6)

        def T(R, t):
            m = torch.zeros(*R.shape[:-2], 4, 4)
            m[..., :3, :3], m[..., :3, 3], m[..., 3, 3] = R, t, 1
            return m
        out = {"el": T(R, p)}
        k = 0
        for f in PARMAK:
            n = len(SINIR[f])
            q = a[..., k:k + n]
            k += n
            local = lambda b, par: self.inv[par] @ self.rest[b]
            zero = torch.zeros(3)
            if f == "bas":
                r1 = axis(-q[..., 0], "x") @ axis(self.s * q[..., 1], "z") @ axis(self.s * q[..., 2], "y")
                i = 3
            else:
                r1 = axis(self.s * q[..., 1], "z") @ axis(-q[..., 0], "x")
                i = 2
            m = out["el"] @ (self.inv["el"] @ self.rest[f + "1"]) @ T(r1, zero.expand(*r1.shape[:-2], 3))
            out[f + "1"] = m
            for j, b in ((i, "2"), (i + 1, "3")):
                r = axis(-q[..., j], "x")
                m = m @ local(f + b, f + str(int(b) - 1)) @ T(r, zero.expand(*r.shape[:-2], 3))
                out[f + b] = m
        out["kol"] = out["el"] @ (self.inv["el"] @ self.rest["kol"])
        return out

    def skin(self, B, normals=False):
        M = torch.stack([B[n] @ self.inv[n] for n in self.names], -3)              # (..., kemik, 4, 4)
        m = torch.einsum("vb,...bij->...vij", self.W, M)
        v = torch.einsum("...vij,vj->...vi", m[..., :3, :3], self.co) + m[..., :3, 3]
        if not normals:
            return v
        n = torch.einsum("...vij,vj->...vi", m[..., :3, :3], self.no)
        return v, torch.nn.functional.normalize(n, dim=-1)

    def tips(self, B, back=.10):
        """Parmak uclarinin etli kismi"""
        return torch.stack([(B[f + "3"] @ torch.tensor([0, self.tiplen[f] - back, -.02, 1.]))[..., :3] for f in PARMAK], -2)


def box_sdf(p, c, R, h):
    """p (..., n, 3) noktalarinin kutuya isaretli uzakligi"""
    q = torch.einsum("...ji,...nj->...ni", R, p - c[..., None, :]).abs() - h
    out = torch.sqrt((q.clamp(min=0) ** 2).sum(-1) + 1e-12)
    return out + q.max(-1).values.clamp(max=0)
