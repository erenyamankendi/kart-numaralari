"""Elleri (ve istenirse paketleri) temas kurallarina gore yeniden cozer. Videosu olmayan numaralar icin.

  python araclar/coz.py kes [adim]      -> blender/cozum/kes.npz

Baslangic: numaralar.py / riffle.py'nin urettigi hareket (kaba niyet). Sonuc: ayni niyet, ama her tasiyan parmak karta deger,
hicbir parmak karta girmez. Kartlar birer (bukulebilir) levha paketi olarak gorulur.
"""
import os
import sys
import time

import numpy as np
import torch

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from el_torch import HI, LO, PARMAK, TorchHand, rot6  # noqa: E402
from glb import DIR, G2B, Glb, Hand  # noqa: E402
from kur import KEMIK, save  # noqa: E402

L, W, T = .88, .63, .003
SIDES = ("Sag", "Sol")
CAPS = [(f, i) for f in PARMAK for i in "123"]
RAD = {"isaret": .085, "orta": .09, "yuzuk": .085, "serce": .078, "bas": .095}


def t64(x):
    return torch.tensor(np.asarray(x, float))


def six(R):
    return np.concatenate([R[..., :, 0], R[..., :, 1]], -1)


class Body:
    """Levha paketi: orta nokta p, eksenler R (x kisa, y uzun, z kalinlik), yarim boyutlar h (kare, 3), y boyunca bukulme kap."""
    def __init__(self, p, R, h, kap=None, free=0.0, on=None):
        n = len(p)
        self.p, self.R, self.h = t64(p), t64(R), t64(np.broadcast_to(h, (n, 3)).copy())
        self.kap = None if kap is None else t64(np.where(abs(kap) < 1e-3, 1e-3, kap))
        self.free = free                      # 0: yeri degismez; buyudukce niyete daha siki bagli
        self.on = t64(np.ones(n) if on is None else on)

    def local(self, v, p, R):
        q = torch.einsum("nji,nvj->nvi", R, v - p[:, None])
        if self.kap is None:
            return q
        k = self.kap[:, None]
        r = 1 / k
        a = torch.atan2(q[..., 1] * torch.sign(r), (r - q[..., 2]) * torch.sign(r))
        d = torch.sqrt(q[..., 1] ** 2 + (r - q[..., 2]) ** 2 + 1e-12)
        return torch.stack([q[..., 0], a * r.abs() * torch.sign(r) * torch.sign(r), (r.abs() - d) * torch.sign(r)], -1)

    def sdf(self, v, p, R):
        q = self.local(v, p, R).abs() - self.h[:, None]
        s = torch.sqrt((q.clamp(min=0) ** 2).sum(-1) + 1e-12) + q.max(-1).values.clamp(max=0)
        return s + (1 - self.on[:, None]) * 9

    def edge(self, p, R):
        g = [(a, b, c) for a in np.linspace(-1, 1, 9) for b in np.linspace(-1, 1, 13) for c in (-1, 0, 1)]
        q = t64(g) * self.h[:, None]
        if self.kap is not None:
            k = self.kap[:, None]
            th = q[..., 1] * k
            q = torch.stack([q[..., 0], torch.sin(th) * (1 / k - q[..., 2]), 1 / k - torch.cos(th) * (1 / k - q[..., 2])], -1)
        return torch.einsum("nij,nvj->nvi", R, q) + p[:, None]


class Problem:
    def __init__(self, name, t, bodies, contacts, hands=("Sag", "Sol"), masa=True, tip_w=1.0, wrist_w=1.0, order=(), sadik=None, duz=(), kavra=(), yuz=()):
        self.name, self.t, self.bodies, self.contacts, self.hands = name, t, bodies, contacts, hands
        self.tip_w, self.wrist_w, self.masa, self.order = tip_w, wrist_w, masa, order
        self.kavra = kavra                    # Tasiyan parmak karti ustten bastirmaz, kenarin yuzune dik basar
        self.yuz = yuz                        # Parmak paketin hangi yuzunde kalir: +1 ust, -1 alt
        self.duz = duz                        # Bu araliklarda iki paket tek deste gibi durur
        self.sadik = t64(np.ones(len(t)) if sadik is None else sadik)      # Niyete kare kare baglilik


def source_hand(clip, side, t):
    """Eski klipteki kemik matrisleri, Blender ekseninde."""
    h = Hand(Glb("eller.glb"), side)
    m = h.world(clip.tracks(), t)
    b = np.eye(4)
    b[:3, :3] = G2B
    return {n: b @ m[:, h.names.index(n)] for n in KEMIK}


def fit_angles(hand, M, steps=350):
    """Verilen iskelete en yakin eklem acilari"""
    wp, w6 = t64(M["el"][:, :3, 3]), t64(six(M["el"][:, :3, :3]))
    want = torch.stack([t64((M[b] @ np.array([0, 0, 0, 1.]))[:, :3]) for b in [f + i for f in PARMAK for i in "23"]] + [
        t64((M[f + "3"] @ np.array([0, hand.tiplen[f] - .1, -.02, 1]))[:, :3]) for f in PARMAK], 1)
    q0 = t64(np.radians([25, 0, 35, 20] * 4 + [0, 5, 0, 15, 15.]))
    x = torch.log((q0 - LO) / (HI - q0)).repeat(len(wp), 1).requires_grad_()
    opt = torch.optim.Adam([x], lr=.08)
    for _ in range(steps):
        opt.zero_grad()
        B = hand.bones(wp, w6, LO + (HI - LO) * torch.sigmoid(x))
        got = torch.cat([torch.stack([B[b][:, :3, 3] for b in [f + i for f in PARMAK for i in "23"]], 1), hand.tips(B)], 1)
        loss = ((got - want) ** 2).sum(-1).mean() * 400 + (x ** 2).mean() * .002 + ((x[1:] - x[:-1]) ** 2).mean() * .2
        loss.backward()
        opt.step()
    return wp, w6, x.detach(), want[:, 10:]


def solve(pr, source, steps=700, weights=None):
    n, t = len(pr.t), pr.t
    wgt = {"batma": 900, "temas": 1500, "ivme": 1.0, "yakin": 1.0, **(weights or {})}
    H, P, tip0 = {}, {}, {}
    for s in pr.hands:
        H[s] = TorchHand(s, .04)
        wp, w6, x, tip0[s] = fit_angles(H[s], source[s])
        P["wp" + s], P["w6" + s], P["q" + s] = wp, w6, x
    for k, b in pr.bodies.items():
        if b.free:
            P["p" + k], P["r" + k] = b.p, t64(six(b.R.numpy()))
    w0 = {s: P["wp" + s].clone() for s in pr.hands}
    P = {k: v.clone().requires_grad_() for k, v in P.items()}
    rate = lambda k: .04 if k[0] == "q" else .004 if k[0] == "w" else .002
    opt = torch.optim.Adam([{"params": [v], "lr": rate(k)} for k, v in P.items()], betas=(.9, .97))
    base = [g["lr"] for g in opt.param_groups]
    tt = t64(t)
    con = []
    for a, b, body, side, parts in pr.contacts:
        h = H[side]
        ix = np.flatnonzero(np.isin(h.part, parts) & (h.palmar | np.isin(h.part, ("isaret3",))))
        on = torch.stack([pr.bodies[x].on for x in body.split("|")]).amax(0) > .5
        con.append(((tt >= a) & (tt <= b) & on, body.split("|"), side, torch.tensor(ix)))
    pairs = [(m, k) for m in range(15) for k in range(m + 1, 15) if CAPS[m][0] != CAPS[k][0] and not (CAPS[m][1] == CAPS[k][1] == "1")]
    pi, pj = torch.tensor(pairs).T
    rr = torch.tensor([RAD[f] for f, _ in CAPS])
    acc = lambda x: ((x[2:] - 2 * x[1:-1] + x[:-2]) ** 2).sum(-1)
    dt4 = (1 / 60 / (t[1] - t[0])) ** 4
    near, t0 = {}, time.time()
    for it in range(steps):
        k = it / steps
        for g, b in zip(opt.param_groups, base):
            g["lr"] = b * (.5 * (1 + np.cos(np.pi * k)) * .97 + .03)
        opt.zero_grad()
        lo = {x: 0. for x in ("batma", "kose", "temas", "ivme", "yakin", "dogal", "parmak", "paket", "masa", "kavra", "yuz")}
        pose = {q: (P["p" + q], rot6(P["r" + q])) if b.free else (b.p, b.R) for q, b in pr.bodies.items()}
        ww = min(1, .15 + 2 * k)
        for s in pr.hands:
            h = H[s]
            q = LO + (HI - LO) * torch.sigmoid(P["q" + s])
            B = h.bones(P["wp" + s], P["w6" + s], q)
            v, no = h.skin(B, True)
            sd = {}
            for nm, b in pr.bodies.items():
                sd[nm] = b.sdf(v, *pose[nm])
                lo["batma"] = lo["batma"] + ww * ((torch.relu(-sd[nm] - .006) ** 2).sum(1) + 6 * (torch.relu(-sd[nm] - .025) ** 2).sum(1)).mean() * wgt["batma"]
                if k > .3:
                    e = b.edge(*pose[nm])
                    if it % 8 == 0 or (s, nm) not in near:
                        with torch.no_grad():
                            near[s, nm] = torch.cat([torch.cdist(x.float(), y.float()).argmin(-1) for x, y in zip(e.split(30), v.split(30))])
                    gi = near[s, nm][..., None].expand(-1, -1, 3)
                    d = e - torch.gather(v, 1, gi)
                    dep = torch.relu(-(d * torch.gather(no, 1, gi)).sum(-1) - .012) * (d.detach().norm(dim=-1) < .2) * b.on[:, None]
                    lo["kose"] = lo["kose"] + ((dep ** 2).sum(1).mean() + 80 * (torch.relu(dep - .008) ** 2).sum(1).mean()) * wgt["batma"]
            for m, bs, side, ix in con:
                if side == s and m.any():
                    d = torch.stack([sd[x][m][:, ix] for x in bs]).amin(0)
                    lo["temas"] = lo["temas"] + (torch.relu(torch.topk(d, 4, 1, largest=False).values.mean(1) - .002) ** 2).sum() / n * wgt["temas"]
            for a, b, x, sd_, prt, sg in pr.yuz:
                m = (tt >= a) & (tt <= b) & (pr.bodies[x].on > .5)
                if sd_ == s and m.any():
                    ix = torch.tensor(np.flatnonzero(np.isin(h.part, prt)))
                    z, hh = pr.bodies[x].local(v[:, ix], *pose[x])[m], pr.bodies[x].h[m][:, None]
                    foot = ((z[..., :2].abs() < hh[..., :2] - .02).all(-1)).double()
                    dz = torch.relu(hh[..., 2] - .004 - sg * z[..., 2])
                    lo["yuz"] = lo["yuz"] + (foot * torch.minimum(dz ** 2, .2 * dz)).sum() / n * 250
            for a, b, x, sd_, part, yan in pr.kavra:                    # yan: kisa eksenin hangi ucundaki yuz (+1 / -1)
                m = (tt >= a) & (tt <= b)
                if sd_ == s and m.any():
                    ix = torch.tensor(np.flatnonzero(h.part == part))
                    z, hh = pr.bodies[x].local(v[:, ix], *pose[x])[m], pr.bodies[x].h[m][:, None]
                    u = torch.sqrt((z[..., 0] - yan * hh[..., 0]) ** 2 + torch.relu(z[..., 1].abs() - hh[..., 1] + .05) ** 2 + torch.relu(z[..., 2].abs() - hh[..., 2] * .4) ** 2 + 1e-10)
                    w = torch.softmax(-u.detach() / .006, 1)
                    dik = -yan * torch.einsum("nvi,ni->nv", no[m][:, ix], pose[x][1][m][:, :, 0])
                    lo["kavra"] = lo["kavra"] + ((torch.relu(.85 - (w * dik).sum(1)) ** 2).sum() * 40 + ((w * u).sum(1) ** 2).sum() * wgt["temas"]) * 4 / n
            tips = h.tips(B)
            lo["yakin"] = lo["yakin"] + ((((tips - tip0[s]) ** 2).sum(-1).mean(1) * pr.sadik).mean() * 1.2 * pr.tip_w + (((P["wp" + s] - w0[s]) ** 2).sum(-1) * pr.sadik).mean() * 1.5 * pr.wrist_w) * wgt["yakin"]
            lo["ivme"] = lo["ivme"] + (acc(P["wp" + s]).mean() * 3e4 + acc(B["el"][:, :3, 1]).mean() * 3e4 + acc(B["el"][:, :3, 2]).mean() * 3e4 + acc(tips).mean() * 1.2e4) * dt4 * wgt["ivme"]
            lo["ivme"] = lo["ivme"] + ((q[2:] - 2 * q[1:-1] + q[:-2]) ** 2).mean() * 1200 * dt4 + ((q[1:] - q[:-1]) ** 2).mean() * 2
            for i in range(4):
                lo["dogal"] = lo["dogal"] + ((q[:, i * 4 + 3] - .55 * q[:, i * 4 + 2]) ** 2).mean() * .5 + (q[:, i * 4 + 1] ** 2).mean() * .3
            lo["dogal"] = lo["dogal"] + (q[:, 16:19] ** 2).mean() * .2
            if pr.masa:
                lo["masa"] = lo["masa"] + (torch.relu(.004 - v[..., 2]) ** 2).sum(1).mean() * 900
            st = torch.stack([B[f + i][:, :3, 3] for f, i in CAPS], 1)
            ln = t64([float(h.rest[f + str(int(i) + 1)][:3, 3].sub(h.rest[f + i][:3, 3]).norm()) if i != "3" else h.tiplen[f] - .06 for f, i in CAPS])
            en = st + torch.stack([B[f + i][:, :3, 1] for f, i in CAPS], 1) * ln[:, None]
            S = st[:, :, None] + (en - st)[:, :, None] * torch.linspace(0, 1, 5)[:, None]
            d = (S[:, pi][:, :, :, None] - S[:, pj][:, :, None, :]).norm(dim=-1).amin((-1, -2))
            lo["parmak"] = lo["parmak"] + (torch.relu(rr[pi] + rr[pj] - .015 - d) ** 2).sum(1).mean() * 400
        for nm, b in pr.bodies.items():
            if b.free:
                p, R = pose[nm]
                lo["yakin"] = lo["yakin"] + (((p - b.p) ** 2).sum(-1).mean() * 3 + ((R - b.R) ** 2).sum((-1, -2)).mean() * .5) * b.free
                lo["ivme"] = lo["ivme"] + acc(b.edge(p, R)[:, ::53]).mean() * 9e3 * dt4 * wgt["ivme"]
        for a, b, x, y in pr.duz:
            m = (tt >= a) & (tt <= b)
            bx, by, (px, Rx), (py, Ry) = pr.bodies[x], pr.bodies[y], pose[x], pose[y]
            want = torch.einsum("nji,nj->ni", by.R[m], bx.p[m] - by.p[m])
            got = torch.einsum("nji,nj->ni", Ry[m], px[m] - py[m])
            lo["paket"] = lo["paket"] + (((got - want) ** 2).sum(-1).mean() * 4000 + ((Ry[m].mT @ Rx[m] - by.R[m].mT @ bx.R[m]) ** 2).sum((-1, -2)).mean() * 200)
        for a, b, up, dn in pr.order:                                    # up, dn'nin ustunde; ic ice gecmezler
            m = (tt >= a) & (tt <= b)
            for x, y, sg in ((up, dn, 1), (dn, up, -1)):
                e = pr.bodies[x].edge(*pose[x])
                sdf = pr.bodies[y].sdf(e, *pose[y])
                lo["paket"] = lo["paket"] + (torch.relu(-sdf[m]) ** 2).sum() / n * 900
        loss = sum(lo.values())
        loss.backward()
        opt.step()
        if it % 200 == 0 or it == steps - 1:
            print(f"{pr.name} {it:5d} {time.time() - t0:5.0f}s {float(loss.detach()):8.3f} " + " ".join(f"{a}:{float(b):.3f}" for a, b in lo.items()), flush=True)
    M = {}
    with torch.no_grad():
        for s in pr.hands:
            B = H[s].bones(P["wp" + s], P["w6" + s], LO + (HI - LO) * torch.sigmoid(P["q" + s]))
            M[s] = np.stack([B[b].numpy() for b in KEMIK], 1)
    return M, {k: (p.detach().numpy(), R.detach().numpy()) for k, (p, R) in pose.items()}


def upsample(M, t, tt):
    """Kemik matrisleri (kare, 16, 4, 4) daha sik zamana"""
    from scipy.interpolate import CubicSpline
    from scipy.spatial.transform import Rotation as Ro, Slerp
    out = np.tile(np.eye(4), (len(tt), M.shape[1], 1, 1))
    for b in range(M.shape[1]):
        out[:, b, :3, :3] = Slerp(t, Ro.from_matrix(M[:, b, :3, :3]))(np.clip(tt, t[0], t[-1])).as_matrix()
    # Yer: bilekten yeniden zincirlenir ki kemik boylari sabit kalsin
    par = [0 if b == 0 or KEMIK[b][-1] == "1" else b - 1 for b in range(len(KEMIK))]
    out[:, 0, :3, 3] = CubicSpline(t, M[:, 0, :3, 3])(tt)
    for b in range(1, len(KEMIK)):
        off = np.einsum("ji,j->i", M[0, par[b], :3, :3], M[0, b, :3, 3] - M[0, par[b], :3, 3])
        out[:, b, :3, 3] = out[:, par[b], :3, 3] + out[:, par[b], :3, :3] @ off
    return out
