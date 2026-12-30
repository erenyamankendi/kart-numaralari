"""Videodaki kesmeyi yeniden kurar: olculen kart koseleri + parmak uclari + temas + ic ice gecmeme, hepsi ayni anda cozulur.

  python araclar/coz_doner.py [adim]     -> indirilen/kesme2/doner_coz.npz
"""
import os
import sys
import time

import cv2
import numpy as np
import torch

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import video_olcum as V  # noqa: E402
from el_torch import HI, LO, NA, PARMAK, TorchHand, box_sdf, rot6  # noqa: E402

torch.manual_seed(1)
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "indirilen", "kesme2", "doner_coz.npz")
L, W, T = .88, .63, .003
H = torch.tensor([W / 2, L / 2, 13 * T])
F = 1000.
N = (V.SON - V.ILK) * 2 + 1                      # 60 kare/sn
at = lambda f: (f - V.ILK) * 2

# Kamera: sihirbazin gozu, 58 derece asagi bakar. Sihirbaz -Y'ye bakar, resmin sagi dunyada -X.
th = np.radians(58)
cz = np.array([0, -np.cos(th), -np.sin(th)])
cx = np.array([-1., 0, 0])
cy = np.cross(cz, cx)
CR = np.stack([cx, cy, cz])                      # dunya -> kamera
CP = np.array([-.12, -.10, .95]) - CR.T @ np.array([0, 0, 3.5])
CRt, CPt = torch.tensor(CR), torch.tensor(CP)
K = np.array([[F, 0, 239.], [0, F, 400.], [0, 0, 1]])


def project(p):
    q = (p - CPt) @ CRt.T
    return torch.stack([F * q[..., 0] / q[..., 2] + 239, F * q[..., 1] / q[..., 2] + 400], -1)


CORNER = torch.tensor([[-W / 2, L / 2, 13 * T], [W / 2, L / 2, 13 * T], [W / 2, -L / 2, 13 * T], [-W / 2, -L / 2, 13 * T]])
SAMPLE = torch.tensor(np.stack([g.ravel() for g in np.meshgrid(np.linspace(-1, 1, 6), np.linspace(-1, 1, 8), [-1, 1], indexing="ij")], -1)) * H

_e = [(a, b, c) for a in np.linspace(-1, 1, 11) for b in np.linspace(-1, 1, 15) for c in (-1, 0, 1) if abs(a) == 1 or abs(b) == 1]
EDGE = torch.tensor(np.array(_e)) * H

# Temas cizelgesi (video karesi): paket, elin parcalari. Hepsi videodan okundu; "tahmin" yazanlar orada gorunmuyor.
u, p3 = "3", lambda *f: [x + "3" for x in f]
TEMAS = [
    # A: once butun parmaklarda, sonra basparmak + isaret arasinda doner, sonra parmaklarin ustune yatar
    (966, 971, "D", ["bas3"]), (966, 971, "D", p3("isaret")), (966, 971, "D", p3("orta")), (966, 971, "D", p3("yuzuk")), (966, 971, "D", p3("serce")),
    (971, 1007.5, "A", ["bas3"]),
    (971, 1002, "A", ["orta3"]), (980, 995, "A", ["orta3"]), (980, 995, "A", ["bas3"]), (971, 994, "A", p3("yuzuk")), (971, 994, "A", p3("serce")),
    (984, 1035, "A", ["isaret3", "isaret2"]),
    (1002, 1055, "A", ["orta3", "orta2", "orta1"]),              # 1002-1012 arasi tahmin: orta parmak paketin altinda
    (1003.5, 1055, "A", ["yuzuk3", "yuzuk2"]),
    (1016, 1055, "A", ["serce3", "serce2", "serce1"]),
    # B: avucta yatar, isaret parmagi kenarini kaldirir, basparmaga yaslanir, geri doner
    (966, 1016, "B", ["el"]), (971, 1022, "B", ["isaret1", "isaret2"]), (971, 1013, "B", ["bas1", "bas2", "el"]),
    (1011, 1046, "B", ["bas3", "bas2"]), (1011, 1041, "B", ["bas1", "el"]),
    (1017, 1024, "B", ["isaret3", "isaret2"]),
    (1049, 1055, "D", ["bas3", "bas2"]), (1049, 1055, "D", p3("orta")), (1049, 1055, "D", p3("yuzuk")), (1049, 1055, "D", p3("serce")), (1048, 1055, "D", ["isaret3"]), (1045, 1055, "D", ["el", "yuzuk1", "orta1", "serce1", "isaret1"]),
]

# Elin hangi parcasi paketin hangi yuzunde: -1 kart yuzu (alt), +1 kart arkasi (ust). Kamera derinligi gormez, bu bilgi onu verir.
F4 = ("isaret", "orta", "yuzuk", "serce")
YUZ = [
    (966, 1000, "A", -1, ["el", *[f + "1" for f in F4], "orta2", "yuzuk2", "serce2"]), (966, 1012, "B", -1, ["el", "bas1", *[f + i for f in F4 for i in "12"]]),
    (1000, 1055, "A", -1, ["el", *[f + "1" for f in F4], "orta2", "orta3"]), (984, 1036, "A", -1, ["isaret2", "isaret3"]),
    (1000, 1055, "A", -1, ["yuzuk2", "serce2"]), (1010, 1055, "A", -1, ["yuzuk3", "serce3"]),
    (1012, 1018, "B", -1, ["el", *[f + i for f in F4 for i in "123"]]), (1018, 1042, "B", -1, [f + i for f in F4 for i in "123"]),
    (1012, 1042, "B", 1, ["bas2", "bas3"]), (1022, 1040, "B", 1, ["bas1"]), (1025, 1037, "B", 1, ["el"]),
    (1043, 1055, "B", -1, ["el", *[f + i for f in F4 for i in "123"]]),
]


def pnp(D):
    """Her olcum karesinde iki olasi durus; arka yuzu kameraya bakan ve surekli olan secilir."""
    O = np.array([[-W / 2, L / 2, 0], [W / 2, L / 2, 0], [W / 2, -L / 2, 0], [-W / 2, -L / 2, 0]])
    out = {}
    for k, p in D.items():
        if any(q is None for q in p):
            continue
        _, R, t, e = cv2.solvePnPGeneric(O, np.array(p, float), K, None, flags=cv2.SOLVEPNP_IPPE)
        out[k] = [(CR.T @ cv2.Rodrigues(r)[0], CR.T @ s[:, 0] + CP, float(x[0])) for r, s, x in zip(R, t, e)]
    return out


def slerp_keys(keys, Rs, ps):
    from scipy.interpolate import PchipInterpolator
    from scipy.spatial.transform import Rotation as Ro, Slerp
    t = np.arange(N) / 2 + V.ILK
    return Slerp(keys, Ro.from_matrix(np.array(Rs)))(np.clip(t, keys[0], keys[-1])).as_matrix(), PchipInterpolator(keys, np.array(ps))(np.clip(t, keys[0], keys[-1]))


def six(R):
    return np.concatenate([R[..., :, 0], R[..., :, 1]], -1)


def init():
    a = pnp(V.A)
    ka = sorted(a)
    Ra, pa = slerp_keys(ka, [a[k][0][0] for k in ka], [a[k][0][1] for k in ka])
    # B: uzun kenari cevresinde acilir. Aci tahminleri baslangictir, kose olculeriyle duzeltilir.
    b = pnp(V.B)
    up = np.array([0, 0, 1.])
    kb, Rb, pb = [], [], []
    open_ = {966: 0, 974: 0, 983: 0, 993: 0, 997: 0, 1001: 0, 1005: 0, 1009: 5, 1011: 10, 1013: 32, 1015: 52, 1017: 62, 1019: 82, 1021: 98, 1025: 135, 1031: 160,
             1036: 155, 1039: 115, 1041: 72, 1043: 12, 1047: 2, 1051: 0, 1055: 0}
    # Uzun eksenin yonu ve mentese kenari (1-2) goruntuden
    line = {966: ((364, 315), (308, 467)), 974: ((394, 375), (262, 540)), 983: ((407, 395), (250, 565)), 993: ((429, 420), (242, 572)), 997: ((427, 450), (220, 540)),
            1001: ((447, 425), (254, 542)), 1005: ((452, 415), (255, 537)), 1009: ((478, 415), (270, 550)), 1011: ((485, 410), (268, 552)), 1013: ((480, 405), (282, 562)),
            1015: ((447, 335), (298, 582)), 1017: ((432, 330), (302, 580)), 1019: ((453, 305), (298, 570)), 1021: ((467, 310), (297, 572)), 1025: ((450, 330), (305, 575)),
            1031: ((420, 337), (312, 565)), 1036: ((430, 335), (305, 560)), 1039: ((435, 325), (300, 552)), 1041: ((440, 290), (302, 545)), 1043: ((417, 335), (305, 558)),
            1047: ((392, 340), (262, 520)), 1051: ((390, 355), (295, 502)), 1055: ((362, 331), (340, 473))}
    ray = lambda q: (lambda d: d / np.linalg.norm(d))(CR.T @ np.array([(q[0] - 239) / F, (q[1] - 400) / F, 1]))
    for k, w in open_.items():
        q1, q2 = line[k]
        r1, r2 = ray(q1), ray(q2)
        z = pa[at(k)][2] - .10 if k > 970 else pa[at(k)][2]
        z += .1 if k > 1043 else 0
        e1, e2 = [CP + r * (z - CP[2]) / r[2] for r in (r1, r2)]
        y = (e1 - e2) / np.linalg.norm(e1 - e2)
        x = np.cross(y, up)
        x /= np.linalg.norm(x)
        R0 = np.stack([x, y, np.cross(x, y)], 1)
        c, s = np.cos(np.radians(w)), np.sin(np.radians(w))
        R = R0 @ np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])                    # sol kenar (-x) yukari
        m = (e1 + e2) / 2
        kb.append(k), Rb.append(R), pb.append(m - R @ np.array([W / 2, 0, 0]))
    Rb, pb = slerp_keys(kb, Rb, pb)
    return six(Ra), pa, six(Rb), pb


def main(steps=2500):
    hand = TorchHand("Sag", .04)
    parts = {q: torch.tensor(np.flatnonzero((hand.part == q) & hand.palmar)) for q in set(hand.part)}
    parts["isaret2"] = torch.tensor(np.flatnonzero(hand.part == "isaret2"))      # Kivrik isaretin sirti da degebilir
    parts["isaret3"] = torch.tensor(np.flatnonzero(hand.part == "isaret3"))
    a6, ap, b6, bp = [torch.tensor(q) for q in init()]
    # Bilek: avuc yukari, parmaklar resimde sol yukari
    def dirc(px, py, depth=0):
        return CR.T @ np.array([px, py, depth])
    y = dirc(-.50, -.86, .0)
    y[2] += .10
    y /= np.linalg.norm(y)
    z = -np.array([0, 0, 1.])
    x = np.cross(y, z)
    x /= np.linalg.norm(x)
    R = np.stack([x, y, np.cross(x, y)], 1)
    w0 = pa = ap.mean(0).numpy() - y * 1.0 + np.array([0, 0, -.28])
    P = {"a6": a6, "ap": ap, "b6": b6, "bp": bp, "w6": torch.tensor(six(R)).repeat(N, 1), "wp": torch.tensor(w0).repeat(N, 1)}
    q0 = torch.tensor(np.radians([25, 0, 35, 20] * 4 + [0, 5, 0, 15, 15.]))
    P["q"] = torch.log((q0 - LO) / (HI - q0)).repeat(N, 1)
    if os.path.exists(OUT) and "--devam" in sys.argv:
        z = np.load(OUT)
        P = {k: torch.tensor(z["P_" + k]) for k in P}
    P = {k: v.clone().requires_grad_() for k, v in P.items()}
    rate = {"a6": .004, "ap": .003, "b6": .004, "bp": .003, "w6": .006, "wp": .006, "q": .04}
    opt = torch.optim.Adam([{"params": [v], "lr": rate[k]} for k, v in P.items()], betas=(.9, .97))
    base = [g["lr"] for g in opt.param_groups]

    def gather(D, m):
        i, j, v = [], [], []
        for k, q in D.items():
            for n, r in enumerate(q):
                if r is not None:
                    i.append(at(k)), j.append(n), v.append(r)
        return torch.tensor(i), torch.tensor(j), torch.tensor(np.array(v, float))
    ga, gb, gt = gather(V.A, 4), gather(V.B, 4), gather(V.UC, 5)
    fr = torch.arange(N) / 2 + V.ILK
    con = [((fr >= s) & (fr <= e), pk, torch.cat([parts[q] for q in ps])) for s, e, pk, ps in TEMAS]
    face = [((fr >= s) & (fr <= e), pk, sg, torch.tensor(np.flatnonzero(np.isin(hand.part, ps)))) for s, e, pk, sg, ps in YUZ]
    huber = lambda x, d: torch.where(x < d, x ** 2, 2 * d * x - d * d)
    sq0, sq1 = fr <= 969, fr >= 1051
    rest = (fr <= 971) | (fr >= 1044)                                          # Paketler birbirine degiyor
    caps = [(f, i) for f in PARMAK for i in ("1", "2", "3")]
    rad = {"isaret": .085, "orta": .09, "yuzuk": .085, "serce": .078, "bas": .095}
    pairs = [(m, n) for m in range(15) for n in range(m + 1, 15) if caps[m][0] != caps[n][0] and not (caps[m][1] == caps[n][1] == "1")]
    pi, pj = torch.tensor(pairs).T
    rr = torch.tensor([rad[f] for f, _ in caps])
    t0 = time.time()
    for it in range(steps):
        k = it / steps
        if "--devam" in sys.argv:
            k = .5 + k / 2
        lr = .5 * (1 + np.cos(np.pi * k)) * .97 + .03
        for g, b in zip(opt.param_groups, base):
            g["lr"] = b * lr
        opt.zero_grad()
        RA, RB = rot6(P["a6"]), rot6(P["b6"])
        q = LO + (HI - LO) * torch.sigmoid(P["q"])
        B = hand.bones(P["wp"], P["w6"], q)
        v = hand.skin(B)
        lo = {}
        px = lambda R, p, g: (project((R[g[0]] @ CORNER[g[1]][..., None])[..., 0] + p[g[0]]) - g[2]).norm(dim=-1)
        lo["A"] = huber(px(RA, P["ap"], ga) / 5, 2).mean() * 1.2
        lo["B"] = huber(px(RB, P["bp"], gb) / 7, 2).mean() * .8
        tips = hand.tips(B)
        lo["uc"] = huber((project(tips[gt[0], gt[1]]) - gt[2]).norm(dim=-1) / 9, 2).mean()
        lo["bilek"] = (((project(P["wp"]) - torch.tensor(V.BILEK, dtype=torch.float64)) / 45) ** 2).mean()
        sa, sb = box_sdf(v, P["ap"], RA, H), box_sdf(v, P["bp"], RB, H)
        ww = min(1, .1 + 2 * k)
        lo["batma"] = ww * ((torch.relu(-sa - .006) ** 2).sum(1) + (torch.relu(-sb - .006) ** 2).sum(1)).mean() * 900
        lo["batma"] = lo["batma"] + ww * ((torch.relu(-sa - .025) ** 2).sum(1) + (torch.relu(-sb - .025) ** 2).sum(1)).mean() * 6000
        # Kart kosesi ve kenari ete girmesin: en yakin deri noktasinin disinda kalmali
        if "--devam" in sys.argv:
            vv, nn = hand.skin(B, True)
            E = torch.cat([(RA @ EDGE.T).mT + P["ap"][:, None], (RB @ EDGE.T).mT + P["bp"][:, None]], 1)
            if it % 3 == 0:
                with torch.no_grad():
                    near_ix = torch.cat([torch.cdist(e.float(), h.float()).argmin(-1) for e, h in zip(E.split(30), vv.split(30))])
            gi = near_ix[..., None].expand(-1, -1, 3)
            d = E - torch.gather(vv, 1, gi)
            dep = torch.relu(-(d * torch.gather(nn, 1, gi)).sum(-1) - .012) * (d.detach().norm(dim=-1) < .2)
            lo["kose"] = ((dep ** 2).sum(1).mean() + 1500 * (torch.relu(dep - .008) ** 2).sum(1).mean()) * 900
        # Paketler ic ice gecmesin
        ca, cb = (RA @ SAMPLE.T).mT + P["ap"][:, None], (RB @ SAMPLE.T).mT + P["bp"][:, None]
        dab, dba = box_sdf(ca, P["bp"], RB, H), box_sdf(cb, P["ap"], RA, H)
        lo["paket"] = ww * ((torch.relu(-dab) ** 2).sum(1) + (torch.relu(-dba) ** 2).sum(1)).mean() * 9000
        for m, X, Rk, pk_ in ((fr <= 1013.5, ca, RB, P["bp"]), (fr >= 1036.5, cb, RA, P["ap"])):      # Once A ustte, sonra B
            z = torch.einsum("nji,nvj->nvi", Rk[m], X[m] - pk_[m][:, None])
            foot = ((z[..., 0].abs() < W / 2) & (z[..., 1].abs() < L / 2)).double()
            dz = torch.relu(H[2] - z[..., 2])
            lo["paket"] = lo["paket"] + (foot * torch.minimum(dz ** 2, .15 * dz)).sum() / N * 4000
        lo["dayan"] = (torch.relu(torch.minimum(dab.min(1).values, dba.min(1).values)[rest] - .002) ** 2).mean() * 3000
        c = 0
        for m, pk, ix in con:
            s = {"A": sa, "B": sb, "D": None}[pk]
            d = torch.minimum(sa, sb)[m][:, ix] if s is None else s[m][:, ix]
            near = torch.topk(d, 4, 1, largest=False).values.mean(1)
            c = c + (torch.relu(near - .002) ** 2).sum()
        lo["temas"] = c / N * 1200 * ww
        c = 0
        for m, pk, sg, ix in face:
            Rk, pk_ = (RA, P["ap"]) if pk == "A" else (RB, P["bp"])
            z = torch.einsum("nji,nvj->nvi", Rk[m], v[m][:, ix] - pk_[m][:, None])
            foot = ((z[..., 0].abs() < W / 2 - .03) & (z[..., 1].abs() < L / 2 - .03)).double()
            dz = torch.relu(H[2] - .006 - sg * z[..., 2])
            c = c + (foot * torch.minimum(dz ** 2, .2 * dz)).sum()
        lo["yuz"] = c / N * 250
        # Bas ve son: deste duzgun
        def square(m, top, topR, bot, botR):
            n = botR[m][:, :, 2]
            return ((top[m] - bot[m] - n * 26 * T) ** 2).sum(-1).mean() * 4000 + ((topR[m] - botR[m]) ** 2).sum((-1, -2)).mean() * 200
        half = RA @ torch.diag(torch.tensor([-1., -1, 1]))                      # A yarim tur dondu
        lo["duz"] = square(sq0, P["ap"], RA, P["bp"], RB) + square(sq1, P["bp"], RB, P["ap"], half)
        # Yumusaklik: noktalarin ivmesi
        acc = lambda x: ((x[2:] - 2 * x[1:-1] + x[:-2]) ** 2).sum(-1)
        lo["ivme"] = (acc(ca[:, ::13]).mean() + acc(cb[:, ::13]).mean()) * 9e3 + acc(P["wp"]).mean() * 3e4 + acc(B["el"][:, :3, 1]).mean() * 3e4 + acc(tips).mean() * 1.2e4
        lo["aci"] = ((q[2:] - 2 * q[1:-1] + q[:-2]) ** 2).mean() * 1200 + ((q[1:] - q[:-1]) ** 2).mean() * 8
        lo["dogal"] = 0
        for i in range(4):
            lo["dogal"] = lo["dogal"] + ((q[:, i * 4 + 3] - .55 * q[:, i * 4 + 2]) ** 2).mean() * .8 + (q[:, i * 4 + 1] ** 2).mean() * .4
        lo["dongu"] = ((q[-6:].mean(0) - q[:6].mean(0)) ** 2).mean() * 6      # Son tutus ilk tutusla ayni
        lo["dogal"] = lo["dogal"] + (q[:, 16:19] ** 2).mean() * .3
        # Parmaklar birbirine girmesin
        st = torch.stack([B[f + i][:, :3, 3] for f, i in caps], 1)
        ln = torch.tensor([float((hand.rest[f + str(int(i) + 1)] if i != "3" else hand.rest[f + "3"])[:3, 3].sub(hand.rest[f + i][:3, 3]).norm()) or hand.tiplen[f] - .06 for f, i in caps])
        en = st + torch.stack([B[f + i][:, :3, 1] for f, i in caps], 1) * ln[:, None]
        g5 = torch.linspace(0, 1, 5)
        S = st[:, :, None] + (en - st)[:, :, None] * g5[:, None]
        d = (S[:, pi][:, :, :, None] - S[:, pj][:, :, None, :]).norm(dim=-1).amin((-1, -2))
        lo["parmak"] = (torch.relu(rr[pi] + rr[pj] - .015 - d) ** 2).sum(1).mean() * 400
        loss = sum(lo.values())
        loss.backward()
        opt.step()
        if it % 250 == 0 or it == steps - 1:
            print(f"{it:5d} {time.time() - t0:5.0f}s {float(loss.detach()):8.3f} " + " ".join(f"{a}:{float(b):.3f}" for a, b in lo.items()), flush=True)
    M = {n: m.detach().numpy() for n, m in B.items()}
    np.savez(OUT, RA=RA.detach(), pA=P["ap"].detach(), RB=RB.detach(), pB=P["bp"].detach(), q=q.detach(), **{"P_" + k: v.detach().numpy() for k, v in P.items()}, **{"M_" + n: m for n, m in M.items()})


if __name__ == "__main__":
    main(int(next((a for a in sys.argv[1:] if a.isdigit()), 2500)))
