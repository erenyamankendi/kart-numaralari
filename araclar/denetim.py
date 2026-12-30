"""Fizik denetimi: uygulamanin yukledigi dosyalara bakar, uretici koda guvenmez.

  python araclar/denetim.py [numara ...] [--ayrinti]

Her karede sorulanlar:
  havada   Eline, masaya ya da tutulan baska karta degmeyen kart var mi? (serbest dusen kart ayrica sinanir)
  denge    Temas noktalarindaki surtunmeli kuvvetler her paketin agirligini ve ivmesini tasiyabiliyor mu?
  batma    Kart ete ne kadar giriyor? Parmak ucu en cok 3-4 mm esner.
  kart     Bir kart baska bir kartin icinden geciyor mu? (duz kartlarda; bukulu kartin icine bakilmaz)
"""
import json
import os
import sys

import numpy as np
from scipy.optimize import nnls
from scipy.spatial import cKDTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from glb import DIR, Glb, Hand, quat  # noqa: E402

GECME = .015                                          # Kart kartin iki yanina birden 1,5 mm'den fazla tasarsa ic ice gecmistir
DEGME, BATMA, MU, G = .022, .040, .65, 98.1           # 2,2 mm; 4 mm; deri-kart surtunmesi; birim/s2
NU, NV = 13, 9


class Trick:
    def __init__(self, name):
        self.name = name
        self.meta = json.load(open(os.path.join(DIR, name + ".json")))
        f = {"riffle": "kartlar"}.get(name, name)
        self.a = np.fromfile(os.path.join(DIR, f + ".bin"), "f4").reshape(self.meta["kare"], 52, -1).astype(float)
        base = Glb("eller.glb")
        clip = Glb(name + ".glb") if os.path.exists(os.path.join(DIR, name + ".glb")) else base
        tr = clip.tracks()
        self.t = np.arange(self.meta["kare"]) / self.meta["fps"]
        self.hands = {s: Hand(base, s) for s in ("Sag", "Sol")}
        self.skin = {s: h.skin(tr, self.t) for s, h in self.hands.items()}
        L, W = self.meta["L"], self.meta["W"]
        self.u, self.v = [g.ravel() for g in np.meshgrid(np.linspace(-.5, .5, NU) * L, np.linspace(-.5, .5, NV) * W, indexing="ij")]
        self.T, self.L, self.W = self.meta["T"], L, W

    def points(self, k):
        """52 kartin yuzey noktalari ve dikleri (52, n, 3), golgelendiriciyle ayni hesap."""
        a, u, v = self.a[k], self.u, self.v
        if self.meta["alan"] == 8:
            kap = a[:, 3:4]
            h = kap * u / 2
            c = np.where(abs(h) < 1e-4, 1, np.sin(h) / np.where(h == 0, 1, h))
            p = np.stack([u * c * np.cos(h), np.broadcast_to(v, h.shape), u * c * np.sin(h)], -1)
            n = np.stack([-np.sin(2 * h), 0 * h, np.cos(2 * h)], -1)
            R = quat(a[:, 4:8])
            return np.einsum("cij,cnj->cni", R, p) + a[:, None, :3], np.einsum("cij,cnj->cni", R, n)
        x, y, z, e, kap, yaw, tw = [a[:, i:i + 1] for i in range(7)]
        h = kap * u / 2
        c = np.where(abs(h) < 1e-4, 1, np.sin(h) / np.where(h == 0, 1, h))
        dx, dz, vv = u * c * np.cos(e + h), u * c * np.sin(e + h) + z + self.T / 2, np.broadcast_to(v, h.shape)
        nx, nz = -np.sin(e + 2 * h), np.cos(e + 2 * h)
        X, Y = dx * np.cos(yaw) - vv * np.sin(yaw) + x, dx * np.sin(yaw) + vv * np.cos(yaw) + y
        r = abs(tw) * np.clip(.5 - np.sign(tw) * u / self.L, 0, 1)
        d = Y + self.W / 2
        P = np.stack([X, -self.W / 2 + d * np.cos(r) - dz * np.sin(r), d * np.sin(r) + dz * np.cos(r)], -1)
        N = np.stack([nx * np.cos(yaw), nx * np.sin(yaw) * np.cos(r) - nz * np.sin(r), nx * np.sin(yaw) * np.sin(r) + nz * np.cos(r)], -1)
        return P, N


def wrench_ok(P, N, c, acc, tork):
    """Temas noktalari P, pakete bakan dikler N: agirlik + ivme surtunme konisiyle karsilanir mi? Artik oran dondurur."""
    if len(P) == 0:
        return 1.0
    a = np.cross(N, [.3, .5, .8])
    a /= np.linalg.norm(a, axis=1, keepdims=True) + 1e-9
    b = np.cross(N, a)
    cols = []
    for q in range(6):
        w = np.pi * 2 * q / 6
        d = N + MU * (np.cos(w) * a + np.sin(w) * b)
        cols.append(np.concatenate([d, np.cross(P - c, d) / .3], 1))
    A = np.concatenate(cols).T
    need = np.concatenate([acc + [0, 0, G], tork / .3])
    need = np.clip(need, -6 * G, 6 * G)
    return nnls(A, need)[1] / max(np.linalg.norm(need), .6 * G)          # Serbest dusende gereken kuvvet sifira yakindir


def groups(P, N, T):
    """Ust uste duran komsu kartlari paket sayar."""
    par = list(range(52))

    def root(i):
        while par[i] != i:
            i = par[i]
        return i
    mid = P[:, P.shape[1] // 2]
    nn = N[:, P.shape[1] // 2]
    for i in range(52):
        for j in range(i + 1, 52):
            d = mid[j] - mid[i]
            if abs(nn[i] @ nn[j]) > .985 and abs(d @ nn[i]) < 1.8 * T * max(1, 1) and np.linalg.norm(d) < .12:
                par[root(j)] = root(i)
    out = {}
    for i in range(52):
        out.setdefault(root(i), []).append(i)
    return list(out.values())


def crossing(tr, k, P, N):
    """Bir kartin noktalari, baska duz bir kartin sinirlari icinde onun iki yanina birden ne kadar tasiyor?"""
    kap = tr.a[k, :, 4 if tr.meta["alan"] == 7 else 3]
    flat = np.abs(kap) < .3
    m, nu, nv = P.shape[1] // 2, NU, NV
    ex = P[:, m + nv] - P[:, m - nv]
    ex /= np.linalg.norm(ex, axis=1, keepdims=True)
    ez = N[:, m]
    ey = np.cross(ez, ex)
    worst = 0.
    for j in np.flatnonzero(flat):
        d = P - P[j, m]
        ic = (abs(d @ ex[j]) < tr.L / 2 - .02) & (abs(d @ ey[j]) < tr.W / 2 - .02)
        z = np.where(ic, d @ ez[j] - kap[j] * (d @ ex[j]) ** 2 / 2, 0)      # Hafif bukulu kartin kendi egrisi cikarilir
        if np.abs(z[j]).max() > .008:                          # Burulmus kart duz levha sayilamaz
            continue
        worst = max(worst, np.minimum(z.max(1), -z.min(1)).max())
    return worst


def check(name, step=2):
    tr = Trick(name)
    rows = []
    for k in range(0, len(tr.t), step):
        P, N = tr.points(k)
        gs = groups(P, N, tr.T)
        com = P.mean(1)
        # Her noktanin ivmesi. Carpma aninda ivme sicrar: once, ortada ve sonra bakilir, biri tutarsa hareket olanakli sayilir
        h, A3 = tr.t[1] * 3, []
        for o in (0, -3, 3):
            if 0 <= k + o - 3 and k + o + 3 < len(tr.t):
                A3.append((tr.points(k + o - 3)[0] - 2 * tr.points(k + o)[0] + tr.points(k + o + 3)[0]) / h ** 2)
        A3 = A3 or [np.zeros_like(P)]
        acc = A3[0].mean(1)
        # Kisa ucuslar (5-6 kare) icin ardisik uc kare: yalnizca serbest dusus sinamasinda
        A1 = [(tr.points(k + o - 1)[0] - 2 * tr.points(k + o)[0] + tr.points(k + o + 1)[0]) / tr.t[1] ** 2 for o in (0, -1, 1) if 0 <= k + o - 1 and k + o + 1 < len(tr.t)]
        V = np.concatenate([tr.skin[s][0][k] for s in ("Sag", "Sol")])
        M = np.concatenate([tr.skin[s][1][k] for s in ("Sag", "Sol")])
        parts = np.concatenate([np.char.add(s + " ", tr.hands[s].part) for s in ("Sag", "Sol")])
        tree = cKDTree(V)
        dist, idx = tree.query(P.reshape(-1, 3))
        sg = np.einsum("ij,ij->i", P.reshape(-1, 3) - V[idx], M[idx])
        inside = (sg < 0) & (dist < .2)
        depth = np.where(inside, dist, 0).reshape(52, -1)
        touch = (np.where(inside, 0, dist) < DEGME).reshape(52, -1)
        # Kume kume: elle temas, masa temasi, sonra birbirine dayanan paketler
        tab = P[..., 2].min(1) < .012
        info, trees = [], [cKDTree(P[g].reshape(-1, 3)) for g in gs]
        for g in gs:
            info.append({"g": g, "el": bool(touch[g].any()), "masa": bool(tab[g].any())})
        held = [q["el"] or q["masa"] for q in info]
        pairs = {}
        for i in range(len(gs)):
            for j in range(i + 1, len(gs)):
                d, m = trees[j].query(P[gs[i]].reshape(-1, 3), distance_upper_bound=.05)
                if (d < .05).any():
                    ok = d < .05                                     # Kenar-yuz temasinda dik, yuzu degen kartinkidir
                    pp, na, nb = P[gs[i]].reshape(-1, 3)[ok], N[gs[i]].reshape(-1, 3)[ok], N[gs[j]].reshape(-1, 3)[m[ok]]
                    pairs[i, j] = (np.concatenate([pp, pp]), np.concatenate([na, nb]))
        for _ in range(len(gs)):
            for i, j in pairs:
                held[i] = held[j] = held[i] or held[j]
        for i, (q, h_) in enumerate(zip(info, held)):
            g = q["g"]
            c, a = com[g].mean(0), acc[g].mean(0)
            q["duser"] = bool(not h_ and min(np.linalg.norm(q3[g].mean((0, 1)) + [0, 0, G]) for q3 in A3 + A1) < .45 * G)
            q["havada"] = not h_ and not q["duser"]
            # denge
            m = touch[g]
            pts = P[g][m]
            ids = idx.reshape(52, -1)[g][m]
            Cp, Cn = [pts], [M[ids]]
            for (x, y), (pp, nn) in pairs.items():
                if i in (x, y):
                    s = np.sign(np.einsum("ij,ij->i", c - pp, nn))[:, None]
                    Cp.append(pp), Cn.append(nn * s)
            if q["masa"]:
                w = P[g].reshape(-1, 3)
                w = w[w[:, 2] < .012]
                Cp.append(w), Cn.append(np.tile([0, 0, 1.], (len(w), 1)))
            # Seyreltme kaynak kaynak yapilir ki az noktali parmak temasi kaybolmasin
            pick = [np.linspace(0, len(x) - 1, min(len(x), 150)).astype(int) for x in Cp]
            Cp, Cn = np.concatenate([x[s] for x, s in zip(Cp, pick)]), np.concatenate([x[s] for x, s in zip(Cn, pick)])
            # Bukulu kart yaydir: kendi esneme kuvveti kati cisim hesabina sigmaz, orada yalnizca temasa bakilir
            esnek = np.abs(tr.a[k, g, 4 if tr.meta["alan"] == 7 else 3]).max() > .3
            q["denge"] = 0. if q["duser"] or (esnek and h_) else min(wrench_ok(Cp, Cn, c, q3[g].mean((0, 1)), np.cross(P[g] - c, q3[g]).mean((0, 1))) for q3 in A3)
            q["tutan"] = sorted(set(parts[ids]))
            q["n"] = len(g)
        rows.append({"t": tr.t[k], "gs": info, "batma": depth.max(), "gecme": crossing(tr, k, P, N), "yer": parts[idx[depth.argmax()]] if depth.max() > 0 else "",
                     "havada": sum(q["n"] for q in info if q["havada"]), "denge": max(q["denge"] for q in info if q["n"] > 0)})
    return tr, rows


def report(name, rows, detail=False):
    n = len(rows)
    air = [r for r in rows if r["havada"]]
    deep = [r for r in rows if r["batma"] > BATMA]
    bal = [r for r in rows if r["denge"] > .25]
    w, x = max(rows, key=lambda r: r["batma"]), max(rows, key=lambda r: r["gecme"])
    cut = [r for r in rows if r["gecme"] > GECME]
    print(f"{name:7s} kare {n:4d} | havada kart {len(air):4d} kare (en cok {max(r['havada'] for r in rows)}) | tasinamayan {len(bal):4d} kare | "
          f"batma>4mm {len(deep):4d} kare (en cok {w['batma'] * 100:.1f} mm, t={w['t']:.2f} {w['yer']}) | "
          f"kart karta giren {len(cut):4d} kare (en cok {x['gecme'] * 100:.1f} mm, t={x['t']:.2f})")
    if detail:
        for r in rows[::6]:
            print(f"  {r['t']:.2f} batma {r['batma'] * 100:4.1f} {r['yer']:12s} " + " || ".join(
                f"{q['n']}k {'HAVADA' if q['havada'] else 'duser' if q['duser'] else ''} d{q['denge']:.2f} {','.join(p.replace('Sag ', '').replace('Sol ', 's:') for p in q['tutan'])}" for q in r["gs"][:4]))
    return not air and not deep and not bal and not cut


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("-")]
    ok = True
    for name in args or ["riffle", "kes", "doner", "yay", "renk"]:
        ok &= report(name, check(name, 1)[1], "--ayrinti" in sys.argv)
    sys.exit(0 if ok else 1)
