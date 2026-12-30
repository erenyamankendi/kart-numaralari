"""eller.glb ve numara kliplerini okur; deriyi her karede yeniden kurar (Blender ekseninde, 1 birim = 10 cm)."""
import json
import os
import struct

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIR = os.path.join(ROOT, "app", "bodrum")
TYPES = {5120: "i1", 5121: "u1", 5122: "i2", 5123: "u2", 5125: "u4", 5126: "f4"}
SIZE = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}
G2B = np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]], float)      # glTF (y yukari) -> Blender (z yukari)


def quat(q):
    x, y, z, w = np.moveaxis(np.asarray(q, float) / np.linalg.norm(q, axis=-1, keepdims=True), -1, 0)
    return np.stack([np.stack([1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], -1),
                     np.stack([2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)], -1),
                     np.stack([2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)], -1)], -2)


class Glb:
    def __init__(self, name):
        raw = open(os.path.join(DIR, name), "rb").read()
        n = struct.unpack("<I", raw[12:16])[0]
        self.j, self.b = json.loads(raw[20:20 + n]), raw[28 + n:]
        self.nodes = self.j["nodes"]
        self.parent = {c: i for i, q in enumerate(self.nodes) for c in q.get("children", [])}
        self.id = {q.get("name"): i for i, q in enumerate(self.nodes)}

    def key(self, i):
        """Iki elin kemik adlari ayni; iskelet adiyla ayrilir."""
        k = i
        while k in self.parent and not self.nodes[k].get("name", "").startswith("Iskelet"):
            k = self.parent[k]
        return self.nodes[k].get("name", ""), self.nodes[i].get("name", "")

    def acc(self, i):
        a = self.j["accessors"][i]
        v, k, t = self.j["bufferViews"][a["bufferView"]], SIZE[a["type"]], np.dtype(TYPES[a["componentType"]])
        o = v.get("byteOffset", 0) + a.get("byteOffset", 0)
        if v.get("byteStride", 0) not in (0, k * t.itemsize):
            s = v["byteStride"]
            r = np.stack([np.frombuffer(self.b, t, k, o + s * n) for n in range(a["count"])])
        else:
            r = np.frombuffer(self.b, t, a["count"] * k, o).reshape(-1, k)
        return r / np.iinfo(t).max if a.get("normalized") else r

    def tracks(self):
        """{(iskelet, kemik): {rotation|translation: (anlar, degerler)}}"""
        out = {}
        for an in self.j.get("animations", []):
            for c in an["channels"]:
                s = an["samplers"][c["sampler"]]
                v = self.acc(s["output"])
                if s.get("interpolation") == "CUBICSPLINE":
                    v = v[1::3]
                out.setdefault(self.key(c["target"]["node"]), {})[c["target"]["path"]] = (self.acc(s["input"])[:, 0], v)
        return out


class Hand:
    """Bir elin derisi, agirliklari ve iskeleti. side: Sag | Sol"""
    def __init__(self, g, side):
        self.g = g
        node = g.nodes[g.id["El" + side]]
        skin = g.j["skins"][node["skin"]]
        self.joints = skin["joints"]
        self.ibm = g.acc(skin["inverseBindMatrices"]).reshape(-1, 4, 4).transpose(0, 2, 1).astype(float)
        prim = next(p for p in g.j["meshes"][node["mesh"]]["primitives"] if g.j["materials"][p["material"]]["name"].startswith("Deri"))
        at = prim["attributes"]
        self.co = g.acc(at["POSITION"]).astype(float)
        self.no = g.acc(at["NORMAL"]).astype(float)
        self.wi, self.w = g.acc(at["JOINTS_0"]).astype(int), g.acc(at["WEIGHTS_0"]).astype(float)
        self.w /= self.w.sum(1, keepdims=True)
        self.tri = g.acc(prim["indices"]).reshape(-1, 3).astype(int)
        self.names = [g.nodes[j]["name"] for j in self.joints]
        own = np.take_along_axis(self.wi, self.w.argmax(1)[:, None], 1)[:, 0]
        self.part = np.array([self.names[i].split(".")[0].split("_")[0] for i in own])

    def world(self, tracks, t):
        """Kemiklerin dunya matrisleri (kare, kemik, 4, 4), glTF ekseninde."""
        g, memo, t = self.g, {}, np.atleast_1d(t)

        def local(i):
            q = g.nodes[i]
            tr = tracks.get(g.key(i), {})

            def val(k, d):
                if k not in tr:
                    return np.broadcast_to(np.array(q.get(k, d), float), (len(t), len(d)))
                x, y = tr[k]
                n = np.clip(np.searchsorted(x, t, "right") - 1, 0, max(0, len(x) - 2))
                m = np.minimum(n + 1, len(x) - 1)
                u = np.clip((t - x[n]) / np.maximum(1e-9, x[m] - x[n]), 0, 1)[:, None]
                a, b = y[n], y[m]
                if k == "rotation":
                    b = np.where((a * b).sum(1, keepdims=True) < 0, -b, b)
                return a * (1 - u) + b * u
            m = np.zeros((len(t), 4, 4))
            m[:, :3, :3] = quat(val("rotation", (0, 0, 0, 1))) * val("scale", (1, 1, 1))[:, None]
            m[:, :3, 3] = val("translation", (0, 0, 0))
            m[:, 3, 3] = 1
            return m

        def full(i):
            if i not in memo:
                memo[i] = full(g.parent[i]) @ local(i) if i in g.parent else local(i)
            return memo[i]
        return np.stack([full(i) for i in self.joints], 1)

    def skin(self, tracks, t):
        """Deri noktalari ve yonleri (kare, nokta, 3), Blender ekseninde."""
        m = self.world(tracks, t) @ self.ibm
        v = np.zeros((len(m), len(self.co), 3))
        n = np.zeros_like(v)
        for k in range(4):
            q = m[:, self.wi[:, k]]
            v += self.w[None, :, k, None] * (np.einsum("fvij,vj->fvi", q[..., :3, :3], self.co) + q[..., :3, 3])
            n += self.w[None, :, k, None] * np.einsum("fvij,vj->fvi", q[..., :3, :3], self.no)
        n /= np.maximum(1e-9, np.linalg.norm(n, axis=-1, keepdims=True))
        return v @ G2B.T, n @ G2B.T
