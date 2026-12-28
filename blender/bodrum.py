"""Eski ahsap masa, borular ve rutubetli duvar.

  blender -b --factory-startup --python-exit-code 1 --python blender/bodrum.py

Dokular burada hesaplanir, disaridan gorsel alinmaz. Ekran karti gerekmez.
Cikti: app/bodrum/oda.glb ve ahsap/duvar dokulari. Olcu: 1 birim = 10 cm.
"""
import math
import os

import bpy
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "app", "bodrum")
N = 2048
K = N / 1024                                  # Piksel olculu izler cozunurlukle buyur
rng = np.random.default_rng(11)


def field(sx, sy, power=2.0, n=N):
    """Kenarlari birlesen gurultu. sx, sy buyudukce o yonde incelir."""
    f = np.fft.fftfreq(n) * n
    r = np.sqrt((f[None, :] / sx) ** 2 + (f[:, None] / sy) ** 2)
    amp = 1 / (1 + r) ** power
    amp[0, 0] = 0
    a = np.fft.ifft2(amp * np.exp(2j * np.pi * rng.random((n, n)))).real
    return (a - a.mean()) / a.std()


def step(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def mix(a, b, k):
    return a + (np.asarray(b) - a) * k[..., None]


def save(name, rgb, data=False):
    h, w = rgb.shape[:2]
    img = bpy.data.images.new(name, w, h, alpha=False)
    img.colorspace_settings.name = "Non-Color" if data else "sRGB"
    px = np.ones((h, w, 4), np.float32)
    px[..., :3] = np.clip(rgb, 0, 1)
    img.pixels.foreach_set(px.ravel())
    img.filepath_raw = os.path.join(OUT, name + ".jpg")
    img.file_format = "JPEG"
    img.save(quality=88)
    print("DOKU", name, os.path.getsize(img.filepath_raw))


def normal(h, strength):
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * strength * K
    dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * strength * K
    n = np.stack([-dx, -dy, np.ones_like(h)], -1)
    return n / np.linalg.norm(n, axis=-1, keepdims=True) * .5 + .5


# ---------------------------------------------------------------- ahsap
PLANKS = 6
v, u = np.mgrid[0:N, 0:N] / N
warp = field(3, 3, 2.2) * .006
pv = (v + warp * .35) * PLANKS
pid = np.floor(pv).astype(int) % PLANKS
edge = np.abs(pv - np.round(pv))
gap = 1 - step(.012, .045, edge + field(20, 20, 1.6) * .006)
grain = np.zeros((N, N))
for i in range(PLANKS):                       # Her tahtanin damari farkli
    g = field(4, 150, 1.25)
    ring = np.sin((v * PLANKS * 5 + field(3, 4, 2.4) * 1.1 + i * 2) * 5)
    grain = np.where(pid == i, g * .7 + ring * .35, grain)
rough = field(30, 60, 1.5)
pits = step(1.7, 2.5, field(45, 70, 1.3))
scratch = np.zeros((N, N))
for _ in range(46):                           # Bicak izleri ve cizikler
    x0, y0, an = rng.random() * N, rng.random() * N, rng.normal(0, .8)
    ln, wd = rng.uniform(30, 260) * K, rng.uniform(.6, 1.8) * K
    px, py = u * N - x0, v * N - y0
    a = px * math.cos(an) + py * math.sin(an)
    b = -px * math.sin(an) + py * math.cos(an) + 6 * K * np.sin(a / 60 / K)
    scratch = np.maximum(scratch, np.exp(-(b / wd) ** 2) * step(0, 12, a) * step(0, 12, ln - a))
stain = step(.5, 1.6, field(4, 4, 2.0))
ringst = np.zeros((N, N))
for cx, cy, r in ((.23, .70, .060), (.80, .30, .055), (.76, .36, .055)):   # Bardak izleri
    d = np.hypot((u - cx) * 1.5, v - cy)
    ringst = np.maximum(ringst, np.exp(-((d - r) / .004) ** 2) * (.6 + .4 * np.sin(np.arctan2(v - cy, u - cx) * 2)))
height = grain * .10 + rough * .05 - gap * 1.6 - pits * .7 - scratch * .8
tone = np.array([.0, .10, -.08, .05, -.12, .07])[pid] + grain * .13 + rough * .05
wood = mix(np.broadcast_to([.33, .215, .135], (N, N, 3)), [.60, .43, .28], np.clip(.42 + tone, 0, 1))
wood = mix(wood, [.13, .085, .06], np.clip(stain * .55 + ringst * .5 + pits * .7, 0, 1))
wood = mix(wood, [.03, .022, .018], np.clip(gap, 0, 1))
wood = mix(wood, [.62, .48, .33], scratch * .35)
save("ahsap", wood)
save("ahsap_normal", normal(height, 1.5), True)
save("ahsap_puruz", np.repeat(np.clip(.72 - stain * .28 + rough * .05 + gap * .2, .25, 1)[..., None], 3, 2), True)

# ---------------------------------------------------------------- rutubetli duvar
rows, cols = 10, 5
bv = v * rows + field(8, 8, 2) * .025
bu = u * cols + (np.floor(bv) % 2) * .5 + field(8, 8, 2) * .02
mort = np.minimum(np.abs(bv - np.round(bv)) / 1.0, np.abs(bu - np.round(bu)) * 2.0)
brick = step(.03, .11, mort + field(40, 40, 1.4) * .012)
bid = (np.floor(bv) * 7 + np.floor(bu % cols) * 13) % 11 / 11
plaster = step(-.15, .15, field(5, 4, 1.7) + .25)         # Siva yer yer dokulmus
fine = field(70, 70, 1.2)
wet = step(-.2, 1.5, field(9, 1.6, 1.8) + (.5 - v) * 1.6)  # Asagi akan nem
mold = step(.7, 1.9, field(12, 9, 1.5) + wet * .8)
bh = brick * .8 + fine * .10 + bid * .2
ph = 1.25 + fine * .07 + field(12, 12, 2) * .12
hgt = bh * (1 - plaster) + ph * plaster
bc = mix(np.broadcast_to([.30, .27, .24], (N, N, 3)), [.40, .22, .16], brick)
bc = bc * (1 + (bid - .5) * .4 + fine * .07)[..., None]
pc = np.broadcast_to([.47, .46, .40], (N, N, 3)) * (1 + fine * .05 + field(6, 6, 2) * .07)[..., None]
wall = mix(bc, pc, plaster)
wall = mix(wall, [.13, .13, .11], wet * .62)
wall = mix(wall, [.09, .13, .08], np.clip(mold, 0, 1) * .75)
save("duvar", wall)
save("duvar_normal", normal(hgt, 2.2), True)
save("duvar_puruz", np.repeat(np.clip(.95 - wet * .62 + fine * .03, .2, 1)[..., None], 3, 2), True)

# ---------------------------------------------------------------- masa ve borular
bpy.ops.wm.read_factory_settings(use_empty=True)
from mathutils import Vector, noise


def material(name, color, rough, metal=0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    return m


def mesh(name, vs, fs, mat, uvs=None, smooth=True):
    me = bpy.data.meshes.new(name)
    me.from_pydata(vs, [], fs)
    me.materials.append(mat)
    if uvs:
        lay = me.uv_layers.new(name="UVMap")
        for lo in me.loops:
            lay.data[lo.index].uv = uvs[lo.vertex_index]
    for p in me.polygons:
        p.use_smooth = smooth
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    return ob


wood_m, iron = material("Ahsap", (1, 1, 1), .8), material("Demir", (.16, .09, .06), .7, .5)
SX, Y0, Y1 = 2.5, -1.62, 1.72                 # Masa ustu sinirlari
TH = .20


def top_z(x, y, k):
    """Tahtalarin farkli yukseklikleri, yamukluk ve cukurlar. Kartlarin altinda z=0'i gecmez."""
    sag = [.0, -.018, -.004, -.024, -.008, -.030][k]
    n = noise.fractal(Vector((x * .9, y * 1.5, k * 5.0)), .9, 2, 4)
    dent = max(0, noise.noise(Vector((x * 3.1, y * 4.2, 9))) - .35)
    away = min(1, max(0, (max(abs(x) - 1.0, abs(y) - .5)) / .5))
    return min(-.001, sag - .010 + n * .018 - dent * .09 + away * n * .02)


nx = 70
for k in range(PLANKS):
    a, b = lambda q: Y0 + (Y1 - Y0) * q / PLANKS, .012
    ya, yb = a(k) + b, a(k + 1) - b
    ex = noise.noise(Vector((k * 3.7, 0, 0))) * .16   # Tahta uclari ayni hizada degil
    prof = [(0, -TH), (0, -.05), (.012, -.016), (.05, 0), (.3, 0), (.5, 0), (.7, 0), (.95, 0), (.988, -.016), (1, -.05), (1, -TH)]
    vs, uv, fs = [], [], []
    for i in range(nx + 1):
        x = -SX - ex + (2 * SX + ex + noise.noise(Vector((k * 5.1, 4, 0))) * .16) * i / nx
        endw = 1 if 0 < i < nx else 0
        for (q, dz) in prof:
            y = ya + (yb - ya) * q
            chip = max(0, noise.noise(Vector((x * 2.6, k * 7 + round(q) * 3, 2))) - .15) * .13
            if dz > -TH and (q < .06 or q > .94):
                y += chip * (1 if q < .5 else -1) * .5
            z = (top_z(x, y, k) + dz - (chip * .5 if .02 > dz > -.03 and dz < 0 else 0)) if dz > -TH else -TH
            if not endw and dz > -TH:
                z -= .02
            vs.append((x, y, z))
            uv.append((x / (2 * SX) + .5, (y - Y0) / (Y1 - Y0) + (dz * .4 if dz <= -.05 else 0)))
    m = len(prof)
    for i in range(nx):
        for j in range(m - 1):
            p = i * m + j
            fs.append((p, p + m, p + m + 1, p + 1))
    fs += [tuple(range(m)), tuple(nx * m + j for j in range(m - 1, -1, -1))]
    mesh(f"Tahta{k}", vs, fs, wood_m, uv)


def box(name, x0, x1, y0, y1, z0, z1, mat):
    vs = [(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]
    fs = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    return mesh(name, vs, fs, mat, [(p[0] * .3 + p[1] * .3, p[2] * .3) for p in vs], False)


for sx in (-1, 1):
    for y in (Y0 + .2, Y1 - .45):
        box("Ayak", sx * 2.1 - .13, sx * 2.1 + .13, y, y + .26, -7, -TH, wood_m)
box("Kusak", -2.2, 2.2, Y0 + .16, Y0 + .24, -.62, -TH, wood_m)
box("Kusak", -2.2, 2.2, Y1 - .24, Y1 - .16, -.62, -TH, wood_m)


def tube(name, pts, r, mat):
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions, cu.bevel_depth, cu.bevel_resolution = "3D", r, 3
    sp = cu.splines.new("POLY")
    sp.points.add(len(pts) - 1)
    for p, c in zip(sp.points, pts):
        p.co = (*c, 1)
    cu.materials.append(mat)
    ob = bpy.data.objects.new(name, cu)
    bpy.context.collection.objects.link(ob)
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.convert(target="MESH")


WALL = 6.6
for x, r in ((-3.9, .16), (-3.4, .09)):
    tube("Boru", [(x, WALL - .3, -7), (x, WALL - .3, 3.0 + x * -.1), (x + .25, WALL - .3, 3.3 + x * -.1), (9, WALL - .3, 3.3 + x * -.1)], r, iron)
for z in (-1.5, 1.2):
    tube("Bilezik", [(-3.9, WALL - .3, z), (-3.9, WALL - .3, z + .22)], .23, iron)

bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, "oda.glb"), export_format="GLB", export_yup=True)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ROOT, "blender", "bodrum.blend"))
print("ODA", os.path.getsize(os.path.join(OUT, "oda.glb")))
