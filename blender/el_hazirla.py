"""Taranmis gercek eli iskelete hazir hale getirir.

  blender -b --factory-startup --disable-autoexec --python-exit-code 1 --python blender/el_hazirla.py

Kaynak: Blender "Human Base Meshes" 1.4.1, Body Male - Realistic (Dan Ulrich, CC0).
https://www.blender.org/download/demo-files/ paketi indirilen/el-modeli/icerik icine acilir.
Yazdigi: blender/el.npz (sag el). riffle.py bunu okur; paket yalnizca bu dosyayi yeniden uretmek icin gerekir.
"""
import glob
import heapq
import os

import bpy
import numpy as np
from mathutils import Matrix

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = glob.glob(os.path.join(ROOT, "indirilen", "el-modeli", "icerik", "*", "human_base_meshes_bundle.blend"))[0]
CUT, SHIFT = -.40, .30       # Kolun kesildigi yer; bilek cizgisini y=0 yapar


def read(o, md, n):
    md.levels = md.render_levels = n
    bpy.context.view_layer.update()
    ev = o.evaluated_get(bpy.context.evaluated_depsgraph_get())
    me = ev.to_mesh()
    co, lv, uv = np.zeros(len(me.vertices) * 3), np.zeros(len(me.loops), int), np.zeros(len(me.loops) * 2)
    me.vertices.foreach_get("co", co)
    me.loops.foreach_get("vertex_index", lv)
    me.uv_layers[0].data.foreach_get("uv", uv)
    ev.to_mesh_clear()
    return co.reshape(-1, 3) * 10, lv.reshape(-1, 4), uv.reshape(-1, 4, 2)


def hand_only(co, f, uv):
    """Parmak ucundan yuzey boyunca ilerleyip yalnizca eli alir (bacak disarida kalir)."""
    tip = co[:, 0].argmin()
    near = np.linalg.norm(co - co[tip], axis=1) < 3.4
    adj = {}
    for a, b in np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 3]], f[:, [3, 0]]]):
        if near[a] and near[b]:
            w = np.linalg.norm(co[a] - co[b])
            adj.setdefault(a, []).append((b, w))
            adj.setdefault(b, []).append((a, w))
    seen, heap = set(), [(0., tip)]
    while heap:
        x, i = heapq.heappop(heap)
        if i in seen or x > 4:
            continue
        seen.add(i)
        for j, w in adj[i]:
            if j not in seen:
                heapq.heappush(heap, (x + w, j))
    P = (co - WR) @ AX.T - np.array([0, SHIFT, 0])
    ok = np.zeros(len(co), bool)
    ok[list(seen)] = True
    ok &= P[:, 1] > CUT
    keep = ok[f].all(1)
    f, uv = f[keep], uv[keep]
    used, inv = np.unique(f, return_inverse=True)
    return P[used], inv.reshape(-1, 4), uv


# Elin kendi eksenleri: +Y parmaklar, +Z elin sirti, basparmak -X (taramadan olculdu).
WR = np.array([-3.74007061, -.57200446, 8.96488056])
AX = np.array([[-.072, .923, -.377], [-.339, -.378, -.861], [-.938, .066, .341]])
AX[1] /= np.linalg.norm(AX[1])
AX[0] -= AX[1] * AX[0].dot(AX[1])
AX[0] /= np.linalg.norm(AX[0])
AX[2] = np.cross(AX[0], AX[1])

bpy.ops.wm.read_factory_settings(use_empty=True)
with bpy.data.libraries.load(SRC) as (a, b):
    b.objects = ["GEO-body_male_realistic"]
body = b.objects[0]
sc = bpy.context.scene
sc.collection.objects.link(body)
body.matrix_world = Matrix()
md = next(m for m in body.modifiers if m.type == "MULTIRES")
co, f, _ = hand_only(*read(body, md, 2))   # 3. duzey yeni ayrinti getirmiyor
np.savez_compressed(os.path.join(ROOT, "blender", "el.npz"), co=co.astype("f4"), f=f.astype("i4"))
print("EL", co.shape, f.shape)
