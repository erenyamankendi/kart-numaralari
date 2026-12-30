"""Ortak: dinlenen el, giris/cikis, kartlarin paketlere dagitilmasi, cozum dosyasinin yazilmasi."""
import os
import sys

import numpy as np
from scipy.spatial.transform import Rotation as Ro

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from glb import G2B, ROOT, Glb, Hand  # noqa: E402

T = .003
KEMIK = ["el"] + [f + i for f in ("isaret", "orta", "yuzuk", "serce", "bas") for i in "123"]
BAZ = Ro.from_euler("z", 90, degrees=True)              # Kartin uzun kenari paketin y ekseni


def ease(t, a, b):
    x = np.clip((np.asarray(t, float) - a) / (b - a), 0, 1)
    return x * x * (3 - 2 * x)


def rest_hand(side):
    """Masada dinlenen el: riffle klibinin ilk karesi."""
    g = Glb("eller.glb")
    h = Hand(g, side)
    m = h.world(g.tracks(), np.array([0.]))[0]
    b = np.eye(4)
    b[:3, :3] = G2B
    return np.stack([b @ m[h.names.index(k)] for k in KEMIK])


def pack_cards(R, p, first, n=26, mess=None):
    """R (kare, 3, 3), p (kare, 3): n kartlik paket. first: en alttaki kartin numarasi. mess (kare, n, 3): duzlemdeki kayma ve donme."""
    out = np.zeros((len(R), n, 8))
    for j in range(n):
        d = np.zeros((len(R), 3))
        r = Ro.from_matrix(R)
        if mess is not None:
            d[:, :2] = mess[:, j, :2]
            r = r * Ro.from_rotvec(np.stack([0 * mess[:, j, 2], 0 * mess[:, j, 2], mess[:, j, 2]], 1))
        d[:, 2] = (j - (n - 1) / 2) * T
        out[:, j, :3] = p + np.einsum("nij,nj->ni", R, d)
        q = (r * BAZ).as_quat()
        q[1:][np.cumsum((q[1:] * q[:-1]).sum(1) < 0) % 2 == 1] *= -1
        out[:, j, 4:] = q
    return out


def rigid(cards, mats, M):
    """Hepsini kareye gore M (kare, 4, 4) ile tasir."""
    c = cards.copy()
    c[..., :3] = np.einsum("nij,ncj->nci", M[:, :3, :3], cards[..., :3]) + M[:, None, :3, 3]
    for i in range(cards.shape[1]):
        c[:, i, 4:] = (Ro.from_matrix(M[:, :3, :3]) * Ro.from_quat(cards[:, i, 4:])).as_quat()
    return c, np.einsum("nij,nbjk->nbik", M, mats)


def save(name, cards, sag, sol, **kw):
    q = cards[..., 4:]
    for k in range(1, len(q)):
        q[k][(q[k] * q[k - 1]).sum(-1) < 0] *= -1
    np.savez_compressed(os.path.join(ROOT, "blender", "cozum", name + ".npz"), kart=cards.astype("f4"), Sag=sag.astype("f8"), Sol=sol.astype("f8"), ad=np.array(KEMIK), **kw)
    print("COZUM", name, len(cards), "kare")
