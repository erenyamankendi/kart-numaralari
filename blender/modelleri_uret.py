"""Kart ve masa modellerini uretir, app/21-kart/models altina GLB olarak yazar.

Calistirma (proje klasorunde):
  blender -b --factory-startup --python blender/modelleri_uret.py

Ekran karti gerekmez: yalnizca modelleme ve disa aktarma yapilir.
Olcu: 1 birim = 10 cm. Kart 0.63 x 0.88 (gercek poker karti 63 x 88 mm).
"""
import math
import os

import bpy

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "app", "21-kart", "models")
W, H, R, T = 0.63, 0.88, 0.035, 0.003


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def material(name, color, rough):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    return m


def half_width(y):
    """Yuvarlatilmis kosede, verilen y icin kartin yari genisligi."""
    d = abs(y) - (H / 2 - R)
    if d <= 0:
        return W / 2
    return W / 2 - R + math.sqrt(max(0.0, R * R - d * d))


def card():
    reset()
    # Kose yaylarini iyi izleyen satirlar; bukulme icin ortada esit araliklar.
    arc = [H / 2 - R + R * math.sin(a * math.pi / 12) for a in range(7)]
    inner = H / 2 - R
    mid = [-inner + 2 * inner * i / 10 for i in range(1, 10)]
    ys = [-y for y in reversed(arc)] + mid + arc
    nx = 8
    row = nx + 1

    verts = []
    for z in (T / 2, -T / 2):
        for y in ys:
            hw = half_width(y)
            verts += [(-hw + 2 * hw * i / nx, y, z) for i in range(row)]
    off = len(ys) * row

    faces, mats = [], []
    for j in range(len(ys) - 1):
        for i in range(nx):
            a = j * row + i
            quad = (a, a + 1, a + row + 1, a + row)
            faces.append(quad)
            mats.append(0)
            faces.append(tuple(v + off for v in reversed(quad)))
            mats.append(1)
    top = len(ys) - 1
    loop = [i for i in range(row)]
    loop += [j * row + nx for j in range(1, top + 1)]
    loop += [top * row + i for i in range(nx - 1, -1, -1)]
    loop += [j * row for j in range(top - 1, 0, -1)]
    for k, a in enumerate(loop):
        b = loop[(k + 1) % len(loop)]
        faces.append((a, a + off, b + off, b))
        mats.append(2)

    me = bpy.data.meshes.new("Kart")
    me.from_pydata(verts, [], faces)
    for name, col in (("On", (1, 1, 1)), ("Arka", (1, 1, 1)), ("Kenar", (0.9, 0.88, 0.82))):
        me.materials.append(material(name, col, 0.45))
    uv = me.uv_layers.new(name="UVMap")
    for p in me.polygons:
        p.material_index = mats[p.index]
        p.use_smooth = p.material_index != 2
        for li in p.loop_indices:
            x, y, _ = me.vertices[me.loops[li].vertex_index].co
            u = x / W + 0.5
            uv.data[li].uv = (1 - u if p.material_index == 1 else u, y / H + 0.5)
    assert not me.validate(verbose=True), "kart geometrisi bozuk"

    ob = bpy.data.objects.new("Kart", me)
    bpy.context.collection.objects.link(ob)
    # Dagitirken kullanilan bukulme.
    ob.shape_key_add(name="Basis")
    key = ob.shape_key_add(name="Bukulme")
    key.value = 0
    for v in key.data:
        v.co.z += 0.10 * ((2 * v.co.y / H) ** 2) - 0.03
    export("kart.glb", morph=True)


def table():
    reset()
    felt = material("Cuha", (0.012, 0.10, 0.075), 0.95)
    wood = material("Ahsap", (0.10, 0.035, 0.015), 0.38)
    # Yuvarlak kenarli masa: profil bir eksen etrafinda dondurulur.
    seg = 96
    profile = [(5.0, 0.0), (5.03, 0.06), (5.12, 0.11), (5.28, 0.12),
               (5.42, 0.07), (5.47, -0.04), (5.42, -0.20), (5.2, -0.28)]
    verts = [(0, 0, 0)]
    for r, z in profile:
        verts += [(r * math.cos(2 * math.pi * s / seg),
                   r * math.sin(2 * math.pi * s / seg), z) for s in range(seg)]
    faces, mats = [], []
    for s in range(seg):
        faces.append((0, 1 + s, 1 + (s + 1) % seg))
        mats.append(0)
    for k in range(len(profile) - 1):
        for s in range(seg):
            a, b = 1 + k * seg + s, 1 + k * seg + (s + 1) % seg
            faces.append((a, a + seg, b + seg, b))
            mats.append(1)
    me = bpy.data.meshes.new("Masa")
    me.from_pydata(verts, [], faces)
    me.materials.append(felt)
    me.materials.append(wood)
    uv = me.uv_layers.new(name="UVMap")
    for p in me.polygons:
        p.material_index = mats[p.index]
        p.use_smooth = p.material_index == 1
        for li in p.loop_indices:
            x, y, _ = me.vertices[me.loops[li].vertex_index].co
            uv.data[li].uv = (x / 2, y / 2)
    assert not me.validate(verbose=True), "masa geometrisi bozuk"
    ob = bpy.data.objects.new("Masa", me)
    bpy.context.collection.objects.link(ob)
    export("masa.glb")


def export(name, morph=False):
    os.makedirs(OUT, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(
        filepath=os.path.join(ROOT, "blender", name.replace(".glb", ".blend")))
    bpy.ops.export_scene.gltf(
        filepath=os.path.join(OUT, name), export_format="GLB",
        export_yup=True, export_morph=morph, export_morph_normal=morph,
        export_animations=False)
    print("YAZILDI", name, os.path.getsize(os.path.join(OUT, name)))


card()
table()
