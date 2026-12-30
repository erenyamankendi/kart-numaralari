"""Tek elle kesme, kart yayi ve renk degistirme: kaba hareketi alir, elleri kartlara gercekten degdirir.

  python araclar/numara_coz.py kes [adim]     sonra: sh araclar/yap.sh kes

Kaba hareket (niyet) araclar/niyet/ altindadir: numaralar.py'nin yazdigi bin + glb.
"""
import json
import os
import random
import sys

import numpy as np
from scipy.spatial.transform import Rotation as Ro

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from coz import L, T, W, Body, Problem, solve, source_hand, upsample  # noqa: E402
from glb import ROOT, Glb  # noqa: E402
from kur import BAZ, ease, save  # noqa: E402

NIYET = os.path.join(ROOT, "araclar", "niyet")
F3 = lambda *f: [x + "3" for x in f]
UC = lambda f: [f + "3", f + "2"]
KOK = ["el", "isaret1", "orta1", "yuzuk1", "serce1"]


class Src:
    def __init__(self, name, step=2):
        self.name = name
        m = json.load(open(os.path.join(NIYET, name + ".json")))
        self.a = np.fromfile(os.path.join(NIYET, name + ".bin"), "f4").reshape(m["kare"], 52, 8).astype(float)
        self.fps, self.tt = m["fps"], np.arange(m["kare"]) / m["fps"]
        self.i = np.unique(np.append(np.arange(0, m["kare"], step), m["kare"] - 1))
        if (m["kare"] - 1) % step:
            self.i = self.i[:-1]
            self.i[-1] = m["kare"] - 1
        self.t = self.tt[self.i]
        self.clip = Glb(os.path.join(NIYET, name + ".glb"))

    def hand(self, side, t=None):
        return source_hand(self.clip, side, self.t if t is None else t)

    def R(self, card, k=None):
        """Kartin deste eksenindeki dondurmesi (x kisa, y uzun)"""
        return (Ro.from_quat(self.a[self.i if k is None else k, card, 4:]) * BAZ.inv()).as_matrix()

    def pack(self, lo, hi, **kw):
        c = (lo + hi) // 2
        return Body(self.a[self.i, lo:hi, :3].mean(1), self.R(c), [W / 2, L / 2, (hi - lo) * T / 2], **kw)


def carry(s, cards, body, new):
    """Paket yeni yerine giderken kartlari da goturur (ara kareler dahil)."""
    from scipy.interpolate import CubicSpline
    from scipy.spatial.transform import Slerp
    p0, R0, (p1, R1) = body.p.numpy(), body.R.numpy(), new
    dR = Ro.from_matrix(R1 @ R0.transpose(0, 2, 1))
    rr, pc, pn = Slerp(s.t, dR)(s.tt), CubicSpline(s.t, p0)(s.tt), CubicSpline(s.t, p1)(s.tt)
    for c in cards:
        s.a[:, c, :3] = rr.apply(s.a[:, c, :3] - pc) + pn
        s.a[:, c, 4:] = (rr * Ro.from_quat(s.a[:, c, 4:])).as_quat()


def kes(steps):
    s = Src("kes")
    A0, A1, B1, C0, C1, D0, D1, E1 = .95, 1.22, 1.92, 1.98, 2.14, 2.20, 2.62, 2.92
    # Ust yari birakilinca parmaklarin ustunden hizlanarak devrilir; sabit hizla suzulmez
    u = np.clip((s.tt - C0) / .115, 0, 1)
    src = np.where((s.tt > C0) & (s.tt < D0), C0 + (D0 - C0) * u ** 2, s.tt) * 60
    j = np.minimum(src.astype(int), len(s.tt) - 2)
    f, a0 = (src - j)[:, None, None], s.a[:, 26:52].copy()
    q1 = a0[j + 1]
    q1[..., 4:] *= np.where((q1[..., 4:] * a0[j][..., 4:]).sum(-1, keepdims=True) < 0, -1, 1)
    s.a[:, 26:52] = a0[j] * (1 - f) + q1 * f
    s.a[:, 26:52, 4:] /= np.linalg.norm(s.a[:, 26:52, 4:], axis=-1, keepdims=True)
    B, A = s.pack(0, 26, free=6.), s.pack(26, 52, free=6.)
    end = s.tt[-1]
    f3 = ("orta", "yuzuk", "serce")
    con = [(0, A0, "A|B", "Sol", ["bas3"]), (0, A0, "B", "Sol", ["isaret3", "isaret2"])]
    con += [(0, D1, "A", "Sol", UC(f)) for f in f3] + [(E1, end, "A|B", "Sol", UC(f)) for f in f3]
    con += [(A0, C0 + .02, "A", "Sol", ["bas3"]), (A0, A1, "B", "Sol", [f + i for f in f3 for i in "23"]), (A1 - .03, D1, "B", "Sol", KOK + ["bas1"]),
            (A1, D0 + .27, "B", "Sol", ["isaret3"]), (A1 + .1, C1 + .05, "B", "Sol", ["isaret1", "orta1"]), (D0 - .08, D0 + .16, "B", "Sol", ["isaret2"]), (C0, D1, "B", "Sol", ["bas3", "bas2"]), (C1, end, "A", "Sol", KOK + ["orta2", "yuzuk2", "serce2"]),
            (E1, end, "A|B", "Sol", ["bas3"]), (E1 + .05, end, "A|B", "Sol", UC("isaret"))]
    pr = Problem("kes", s.t, {"A": A, "B": B}, con, hands=("Sol",), order=[(0, 1.95, "A", "B"), (2.3, end, "B", "A")], duz=[(0, A0 - .02, "A", "B"), (E1 + .06, end, "B", "A")], tip_w=.35, wrist_w=.6)
    M, pose = solve(pr, {"Sol": s.hand("Sol")}, steps)
    carry(s, range(26), B, pose["B"])
    carry(s, range(26, 52), A, pose["A"])
    sag = np.stack(list(s.hand("Sag", s.tt).values()), 1)
    save("kes", s.a, sag, upsample(M["Sol"], s.t, s.tt))


def yay(steps):
    s = Src("yay")
    G, UP, S0, S1, TAP0, TAP1, OUT = .55, 1.10, 1.22, 1.96, 2.70, 3.10, 3.80
    rnd = random.Random(5)
    rel = np.array([S0 + (S1 - S0) * (i / 51) ** .93 + rnd.uniform(-.001, .001) for i in range(52)])
    land = rel + .08 + .11 * ease(rel, S0 - .1, S0 + .62)

    def slab(mask, pay):
        n = len(s.t)
        p, R, h, kap, on = np.zeros((n, 3)), np.tile(np.eye(3), (n, 1, 1)), np.tile([W / 2, L / 2, T], (n, 1)), np.zeros(n), mask.any(1)
        for k in range(n):
            j = np.flatnonzero(mask[k])
            if len(j):
                c = j[len(j) // 2]
                p[k], R[k] = s.a[s.i[k], j, :3].mean(0), s.R(c, s.i[k])
                h[k, 2], kap[k] = len(j) * T / 2, s.a[s.i[k], c, 3]
                h[k, :2] += pay(s.t[k])                    # Daginik kartlar paketin disina tasar
        return Body(p, R, h, kap=kap, on=on)
    t = s.t[:, None]
    low = slab((t <= G) | (t >= land), lambda q: .035 * (S0 < q < TAP1 - .1))
    top = slab((t > G) & (t < rel), lambda q: np.array([.010, .006]) * (q > UP - .1))
    end = s.tt[-1]
    con = [(G - .06, S1 - .02, "ust|alt", "Sag", UC(f)) for f in ("isaret", "orta", "yuzuk", "bas")] + [(TAP0, TAP1, "alt", "Sag", UC(f)) for f in ("isaret", "orta", "bas")]
    con += [(0, G + .05, "alt|ust", "Sol", UC(f)) for f in ("isaret", "orta", "yuzuk", "serce", "bas")] + [(TAP0, end, "alt", "Sol", UC(f)) for f in ("isaret", "orta", "yuzuk", "serce", "bas")]
    con += [(land[0] + .04, end, "alt", "Sol", KOK)] + [(land[0] + .04, TAP0, "alt", "Sol", [f + "1", f + "2"]) for f in ("isaret", "yuzuk", "serce")]
    low.on[(s.t >= land[0] - .08) & (s.t < land[0])] = 1         # Ilk kart inmeden parmaklar yerini almis olur
    ilk = int(np.searchsorted(s.t, land[0] + .02))
    for k in np.flatnonzero((s.t >= land[0] - .08) & (s.t < land[0] + .02)):
        low.p[k], low.R[k], low.h[k], low.kap[k] = low.p[ilk], low.R[ilk], low.h[ilk], low.kap[ilk]
    pr = Problem("yay", s.t, {"alt": low, "ust": top}, con, yuz=[(land[0] - .08, TAP0 - .1, "alt", "Sol", KOK + [f + i for f in ("isaret", "orta", "yuzuk", "serce") for i in "23"], -1)], tip_w=.35, wrist_w=.6)
    M, _ = solve(pr, {q: s.hand(q) for q in ("Sag", "Sol")}, steps)
    save("yay", s.a, *[upsample(M[q], s.t, s.tt) for q in ("Sag", "Sol")])


def renk(steps):
    s = Src("renk")
    IN, P0, P1, Q0, Q1, F0, F1, OFF, END = 1.25, 1.30, 1.55, 1.62, 2.05, 2.18, 2.55, 2.70, 3.45
    end = s.tt[-1]
    deck, two, one = s.pack(0, 50), s.pack(50, 51), s.pack(51, 52)
    con = [(0, end, "deste", "Sol", UC(f)) for f in ("isaret", "orta", "yuzuk", "serce", "bas")] + [(0, end, "deste", "Sol", KOK)]
    con += [(IN, Q0, "bir", "Sag", UC("orta")), (IN, Q0, "bir", "Sag", UC("isaret")), (IN, Q0, "bir", "Sag", UC("yuzuk")), (Q0 - .04, F1, "iki", "Sag", ["el"]),
            (F0, OFF, "iki", "Sag", UC("orta")), (Q1, OFF, "iki", "Sag", ["orta1", "orta2", "yuzuk1", "isaret1"])]
    pr = Problem("renk", s.t, {"deste": deck, "iki": two, "bir": one}, con, tip_w=.35, wrist_w=.6)
    M, _ = solve(pr, {q: s.hand(q) for q in ("Sag", "Sol")}, steps)
    save("renk", s.a, *[upsample(M[q], s.t, s.tt) for q in ("Sag", "Sol")])


def riffle(steps):
    """Kartlarin hareketi dogru; yalnizca eller duzeltilir. Bukulu riffle aninda (1.6-3.3 sn) eski, denetimden gecen durus korunur."""
    m = json.load(open(os.path.join(NIYET, "riffle.json")))
    a = np.fromfile(os.path.join(NIYET, "kartlar.bin"), "f4").reshape(m["kare"], 52, 7).astype(float)
    tt = np.arange(m["kare"]) / m["fps"]
    i = np.arange(0, m["kare"], 2)
    t, side = tt[i], np.array(m["taraf"])
    clip = Glb(os.path.join(NIYET, "eller.glb"))

    def slab(cards, on):
        q = a[i][:, cards]
        mid = q[:, len(cards) // 2]
        e, yaw = mid[:, 3], 0 * mid[:, 5]
        R = np.stack([np.stack([-np.sin(yaw), np.cos(yaw), 0 * e], -1), np.stack([np.cos(e), 0 * e, np.sin(e)], -1), np.zeros((len(t), 3))], 2)
        R[..., 0] *= -1                                           # sag elli eksen: x kisa, y uzun, z ust
        R[..., 2] = np.cross(R[..., 0], R[..., 1])
        p = q[..., :3].mean(1) + [0, 0, T / 2]
        h = np.tile([W / 2, L / 2, len(cards) * T / 2], (len(t), 1))
        h[:, 2] = np.maximum(h[:, 2], np.ptp(q[..., 2], axis=1) / 2 + T / 2)
        return Body(p, R, h, kap=mid[:, 4], on=on)
    r, l = np.flatnonzero(side == -1), np.flatnonzero(side == 1)
    flat = (t < 1.5) | (t > 3.4)
    bodies = {"Sag": slab(r, flat), "Sol": slab(l, flat)}
    con = []
    for s in ("Sag", "Sol"):
        con += [(.55, 1.55, s if f != "bas" or s == "Sag" else "Sag|Sol", s, UC(f)) for f in ("orta", "yuzuk", "bas")] + [(.55, 1.45 if s == "Sag" else .95, "Sag|Sol" if s == "Sol" else "Sag", s, UC("isaret"))]
        con += [(5.3, 5.68, "Sag|Sol", s, UC(f)) for f in ("orta", "yuzuk", "bas")]
    con += [(3.85, 4.7, "Sag|Sol", "Sag", UC(f)) for f in ("isaret", "orta", "yuzuk", "bas")] + [(3.8, 4.6, "Sag|Sol", "Sol", ["el", "isaret1", "orta1"])]
    pr = Problem("riffle", t, bodies, con, tip_w=1.5, wrist_w=2, sadik=np.where(flat, 1, 30.), kavra=[(.95, 1.42, "Sag", "Sag", f + "3", -1 if f == "bas" else 1) for f in ("orta", "bas")])
    M, _ = solve(pr, {q: source_hand(clip, q, t) for q in ("Sag", "Sol")}, steps)
    save("riffle", np.zeros((len(tt), 52, 8)), *[upsample(M[q], t, tt) for q in ("Sag", "Sol")], bin=False)


if __name__ == "__main__":
    globals()[sys.argv[1]](int(sys.argv[2]) if len(sys.argv) > 2 else 700)
