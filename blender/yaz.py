"""Cozulmus hareketi Blender iskeletine isler ve uygulamanin dosyalarini yazar.

  blender -b --factory-startup --python-exit-code 1 --python blender/yaz.py -- doner [...]

Okur:  blender/cozum/<ad>.npz   kart (kare, 52, 8): x, y, z, bukulme, dondurme;  Sag, Sol (kare, 16, 4, 4): kemik matrisleri;  ad (16)
Yazar: app/bodrum/<ad>.{glb,bin,json}
"""
import json
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import riffle as R  # noqa: E402

FPS = 60
SIDES = (("Sag", 1), ("Sol", -1))


def clip(name, arms):
    z = np.load(os.path.join(R.ROOT, "blender", "cozum", name + ".npz"))
    n, path = len(z["kart"]), os.path.join(R.OUT, name)
    bpy.context.scene.frame_start, bpy.context.scene.frame_end = 0, n - 1
    for side, s in SIDES:
        arm, rest, _ = arms[side]
        arm.animation_data_clear()
        parent = {b.name: (b.parent.name if b.parent else None) for b in arm.data.bones}
        local = {b: (rest[p].inverted() @ rest[b]) if p else rest[b] for b, p in parent.items()}
        elbow, prev, names = Vector((-s * 1.45, 3.1, .75)), {}, [str(q) for q in z["ad"]]
        for pb in arm.pose.bones:
            pb.rotation_mode = "QUATERNION"
        for fr in range(n):
            m = {b: Matrix(q.tolist()) for b, q in zip(names, z[side][fr])}
            w = m["el"].to_translation()
            m["kol"] = Matrix.Translation(w) @ R.frame((elbow - w).normalized(), m["el"].to_3x3() @ Vector((0, 0, 1))).to_4x4()
            for b, q in m.items():
                p = parent[b]
                basis = local[b].inverted() @ ((m[p].inverted() @ q) if p else q)
                r, pb = basis.to_quaternion(), arm.pose.bones[b]
                if b in prev and prev[b].dot(r) < 0:
                    r.negate()
                prev[b] = pb.rotation_quaternion = r
                pb.keyframe_insert("rotation_quaternion", frame=fr)
                if not p:
                    pb.location = basis.to_translation()
                    pb.keyframe_insert("location", frame=fr)
    if "bin" not in z or z["bin"]:
        z["kart"].astype("<f4").tofile(path + ".bin")
        with open(path + ".json", "w") as f:
            json.dump({"fps": FPS, "kare": n, "sure": (n - 1) / FPS, "kart": 52, "alan": 8, "L": R.L, "W": R.W, "T": R.T}, f)
    bpy.ops.object.select_all(action="DESELECT")
    for arm, _, _ in arms.values():
        arm.select_set(True)
    bpy.ops.export_scene.gltf(filepath=path + ".glb", export_format="GLB", use_selection=True, export_animations=True,
                              export_yup=True, export_optimize_animation_size=True)
    print("YAZILDI", name, n)


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.render.fps = FPS
    mats = {n: R.material(n, (1, 1, 1), .6) for n in ("deri", "kumas")}
    arms = {side: R.build_hand(s, mats) for side, s in SIDES}
    for name in sys.argv[sys.argv.index("--") + 1:]:
        clip(name, arms)


if __name__ == "__main__":
    main()
