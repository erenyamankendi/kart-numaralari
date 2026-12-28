"""Riffle karistirma ve kopru numarasi: iki iskeletli el ve 52 kart.

  blender -b --factory-startup --python-exit-code 1 --python blender/riffle.py

Yazdiklari:
  app/bodrum/eller.glb    iki el, iskelet animasyonuyla
  app/bodrum/kartlar.bin  her kare icin 52 kart: x, y, z, egim, bukulme, donus
  app/bodrum/riffle.json  sure, kare sayisi, olculer
  blender/riffle.blend    Blender'da acip izlemek icin sahne

Olcu: 1 birim = 10 cm. Seyirci -Y tarafinda, sihirbaz +Y tarafinda.
Kartlarin uzun kenari X boyunca uzanir. s=-1 seyircinin solu (sihirbazin sag eli).
"""
import array
import json
import math
import os
import random

import bpy
from mathutils import Matrix, Quaternion, Vector, noise

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "app", "bodrum")
FPS, END = 60, 6.6
FRAMES = int(FPS * END) + 1
L, W, T = 0.88, 0.63, 0.003
OV = 0.07            # Her kartin orta cizgiyi gectigi miktar
TH_RIFFLE = 0.95     # Riffle'da bukulme acisi (radyan)
TH_BRIDGE = 0.75     # Koprude bukulme acisi
H_BRIDGE = 0.46
rnd = random.Random(7)

# ---------------------------------------------------------------- zaman
GRIP, SPLIT, PLACED = 0.55, 0.90, 1.45
BENT, RIF0, RIF1 = 1.90, 1.98, 2.88
UP0, UP1 = 3.22, 3.60
CAS0, CAS1 = 3.70, 4.45
PUSH0, PUSH1 = 4.68, 5.15
SQ1, REST = 5.60, 6.20


def ease(t, a, b):
    x = min(1.0, max(0.0, (t - a) / (b - a)))
    return x * x * (3 - 2 * x)


def lerp(a, b, k):
    return a + (b - a) * k


# ---------------------------------------------------------------- kartlar
def riffle_order():
    """26'sar kart, cogu tek tek, arada ikili dusen gercekci sira."""
    left = {1: 26, -1: 26}
    out, s = [], 1
    while left[1] or left[-1]:
        run = 1 if rnd.random() < 0.8 else 2
        for _ in range(min(run, left[s])):
            out.append(s)
            left[s] -= 1
        s = -s
    return out


ORDER = riffle_order()
CARDS, seen = [], {1: 0, -1: 0}
for m, s in enumerate(ORDER):
    j = seen[s]
    seen[s] += 1
    CARDS.append({"m": m, "s": s, "j": j, "k": j if s == 1 else 26 + j,
                  "dy": rnd.uniform(-.012, .012), "yaw": rnd.uniform(-.018, .018)})


def chord(u, a0, kap):
    """Merkezden u kadar uzaktaki noktanin (x, z) farki; a0 merkez egimi."""
    h = kap * u / 2
    sinc = math.sin(h) / h if abs(h) > 1e-6 else 1.0
    return u * sinc * math.cos(a0 + h), u * sinc * math.sin(a0 + h)


def from_end(s, outer, x, z, tilt, kap):
    """Bir ucu bilinen karttan merkez durumu. tilt: ice dogru yukselme acisi."""
    u = (L / 2) * (s if outer else -s)
    a_end = -s * tilt
    a0 = a_end - kap * u
    dx, dz = chord(u, a0, kap)
    return x - dx, z - dz, a0, kap


def hold_theta(t):
    return TH_RIFFLE * ease(t, PLACED, BENT)


def outer_x(t):
    return lerp(L + .03, L - OV, ease(t, PLACED + .1, BENT))


def bridge_h(t):
    return H_BRIDGE - .09 * ease(t, CAS0, CAS1)


def card_state(c, t):
    m, s, j, k = c["m"], c["s"], c["j"], c["k"]
    mess = ease(t, SPLIT, PLACED) * (1 - ease(t, PUSH1, SQ1 - .1))
    dy, yaw = c["dy"] * mess, c["yaw"] * mess * .6
    tilt = math.asin((m - j) * T / L)
    if t < PLACED:
        e = ease(t, SPLIT, PLACED)
        top = s == -1
        x = s * (L / 2 + .03) * (e if top else ease(t, SPLIT + .12, PLACED))
        z = lerp(k, j, e) * T + (.30 * math.sin(math.pi * e) if top else 0)
        a = (.16 * math.sin(math.pi * e)) if top else 0
        return x, dy, z, a, 0.0, yaw
    if t < UP0:
        rel = RIF0 + (RIF1 - RIF0) * (m / 51)
        fall = ease(t, rel, rel + .075)
        th = hold_theta(t) * (1 - .14 * math.exp(-max(0, rel - t) / .05)) * (1 - fall)
        x, z, a, kap = from_end(s, True, s * outer_x(t), j * T, tilt * fall, th / L)
        return x, dy, z, a, kap, yaw
    if t < PUSH0:
        up = ease(t, UP0, UP1)
        rel = CAS0 + (CAS1 - CAS0) * (m / 51)
        q = min(1, max(0, (t - rel) / .13))
        keep = up * (1 - q * q)
        x, z, a, kap = from_end(s, False, -s * OV, m * T + bridge_h(t) * keep,
                                tilt * (1 - keep), -TH_BRIDGE * keep / L)
        return x, dy, z, a, kap, yaw
    e = ease(t, PUSH0, PUSH1)
    x, z, a, kap = from_end(s, False, -s * OV, m * T, tilt, 0)
    return lerp(x, 0, e), dy, lerp(z, m * T, e), lerp(a, 0, e), 0.0, yaw


def lowest_held(s, t):
    """Basparmagin tuttugu en alttaki kart (yoksa en ustteki)."""
    mine = [c for c in CARDS if c["s"] == s]
    for c in mine:
        if t < RIF0 + (RIF1 - RIF0) * (c["m"] / 51):
            return c
    return mine[-1]


def end_point(c, t, inner=True):
    x, y, z, a, kap, _ = card_state(c, t)
    u = (L / 2) * (-c["s"] if inner else c["s"])
    dx, dz = chord(u, a, kap)
    return x + dx, z + dz


# ---------------------------------------------------------------- el olculeri
# Yerel eksen: +Y parmaklar, +Z elin sirti. Sag elde basparmak -X tarafinda.
FINGERS = {
    "isaret": ((-.27, .93, .02), (.42, .26, .20), .083),
    "orta": ((-.09, .97, .03), (.46, .30, .21), .085),
    "yuzuk": ((.09, .93, .02), (.43, .28, .20), .080),
    "serce": ((.25, .85, 0), (.33, .20, .18), .070),
}
THUMB = ((-.20, .22, -.05), (.44, .33, .26), .100)
SPLAY = {"isaret": -.10, "orta": -.02, "yuzuk": .06, "serce": .15}


def chains(side):
    """side=+1 sag el, -1 sol el (ayna)."""
    out = {}
    for n, (p, ls, r) in FINGERS.items():
        d = Vector((math.sin(SPLAY[n]) * side, math.cos(SPLAY[n]), -.05)).normalized()
        out[n] = (Vector((p[0] * side, p[1], p[2])), ls, r, d, Vector((0, 0, 1)))
    p, ls, r = THUMB
    out["bas"] = (Vector((p[0] * side, p[1], p[2])), ls, r,
                  Vector((-.70 * side, .68, -.12)).normalized(),
                  Vector((-.55 * side, -.35, .75)).normalized())
    return out


def frame(d, pole):
    """Y=d, X mentese, Z sirt tarafi."""
    x = d.cross(pole)
    if x.length < 1e-4:
        x = d.cross(Vector((1, 0, 0)))
    x.normalize()
    return Matrix((x, d, x.cross(d))).transposed()


def solve(base, target, ls, pole, couple):
    """Uc kemikli parmagi hedefe uzatir; kemik yonlerini dondurur."""
    v = target - base
    dist = max(.05, v.length)

    def tip(f):
        a, b = f, f * (1 + couple)
        return (ls[0] + ls[1] * math.cos(a) + ls[2] * math.cos(b),
                ls[1] * math.sin(a) + ls[2] * math.sin(b))
    lo, hi = .04, 1.9
    for _ in range(26):
        mid = (lo + hi) / 2
        if math.hypot(*tip(mid)) > dist:
            lo = mid
        else:
            hi = mid
    f = lo
    tx, ty = tip(f)
    beta = math.atan2(ty, tx)
    d = v.normalized()
    e = (pole - d * pole.dot(d))
    e = e.normalized() if e.length > 1e-4 else Vector((0, 0, 1))
    dirs = [d * math.cos(g) + e * math.sin(g) for g in (beta, beta - f, beta - f * (1 + couple))]
    miss = abs(math.hypot(tx, ty) - v.length)
    return dirs, d.cross(e).normalized(), miss


# ---------------------------------------------------------------- el pozlari
# Konumlar "yan" eksende: x disariya dogru pozitif, sonra s ile carpilir.
def pose(wrist, fwd, back, tips):
    return {"w": Vector(wrist), "f": Vector(fwd), "b": Vector(back),
            "t": [Vector(p) for p in tips]}  # isaret, orta, yuzuk, serce, bas


def p_rest(s, t):
    return pose((1.12, 1.02, .16), (-.10, -1, -.03), (.05, 0, 1),
                [(.86, -.62, .07), (1.02, -.72, .07), (1.19, -.66, .07), (1.36, -.50, .06), (.52, .02, .08)])


def p_hold(s, t):
    """Deste ya da paket: basparmak yakin kenarda, parmaklar uzak kenarda."""
    e = ease(t, SPLIT, PLACED) if t < PUSH0 else 0
    top = s == -1 and t < PUSH0
    lift = .30 * math.sin(math.pi * e) if top else 0
    x = .47 * (e if s == -1 or t > PUSH0 else ease(t, SPLIT + .12, PLACED))
    base = .10 if (top and e < .5) else .035
    z = lift + base
    return pose((.44 + x * .35, .98, .40 + lift), (-.02, -1, -.02), (.10, .12, 1),
                [(.13 + x * .55, -W / 2 - .05, z), (.28 + x * .62, -W / 2 - .06, z),
                 (.42 + x * .62, -W / 2 - .05, z), (.55 + x * .62, -W / 2 + (.02 if x < .1 else -.04), max(.06, z)),
                 (.17 + x * .22, W / 2 + .05, z + .02)])


def p_riffle(s, t):
    c = lowest_held(s, t)
    ex, ez = end_point(c, min(t, RIF1))
    done = ease(t, RIF1 - .03, RIF1 + .12)
    th = hold_theta(t)
    tz = lerp(ez - .045, .22, done)
    tx = max(.10, abs(ex) + .05) + .04 * done
    n = 26 - c["j"]
    top_z = c["j"] * T + n * T + .10 * th
    return pose((.55, .97, .40 + .03 * th), (-.05, -1, -.06), (.14, .10, 1),
                [(.38, -.20, top_z + .05), (.46, -W / 2 - .055, .06),
                 (.60, -W / 2 - .055, .055), (.73, -W / 2 - .04, .055),
                 (tx, W / 2 - .07, max(.055, tz))])


def arc_z(xp, t, hold):
    """Kopru altindaki yukseklik (yan eksende xp noktasinda)."""
    d = xp + OV
    r = L / TH_BRIDGE
    return bridge_h(t) - r * (1 - math.sqrt(max(0, 1 - (d / r) ** 2))) if hold else 0


def p_bridge(s, t):
    up = ease(t, UP0, UP1)
    fall = ease(t, CAS0 + .02, CAS1 + .05)
    under = max(.05, arc_z(.60, t, True) * up - .075)
    out = ease(t, CAS0 - .09, CAS0 + .10)      # Parmak uclari dusen kartlarin yolundan cekilir
    under = lerp(under, .055, out)
    top = 52 * T + bridge_h(t) * up * (1 - ease(t, CAS1 - .12, CAS1 + .06)) + .045 + .08 * fall
    o = .10 * fall
    return pose((.86 + o + .06 * out, .72, .36 - .04 * fall), (-.12, -1, -.10), (.86, 0, -.38),
                [(.60 + .29 * out, -.31, under + .02), (.57 + .32 * out, -.19, under),
                 (.58 + .32 * out, -.06, under), (.62 + .29 * out, .08, under),
                 (.11 + .10 * fall, .10, top)])


def p_push(s, t):
    xo = lerp(L - OV, L / 2, ease(t, PUSH0, PUSH1)) + .02
    return pose((xo + .20, .86, .30), (-.10, -1, -.05), (1, 0, .12),
                [(xo + .07, -.74, .36), (xo + .06, -.80, .24), (xo + .06, -.74, .14), (xo + .06, -.56, .07),
                 (xo - .06, W / 2 + .06, .16)])


def p_square(s, t):
    p = p_hold(s, PUSH1 + 1)
    tap = .035 * math.sin((t - PUSH1) / (SQ1 - PUSH1) * math.pi * 2) ** 2 if PUSH1 < t < SQ1 else 0
    for i in range(5):
        p["t"][i].y += tap * (-1 if i < 4 else 1)
    return p


KEYS = [(0, p_rest), (.12, p_rest), (GRIP, p_hold), (PLACED, p_hold), (PLACED + .22, p_riffle),
        (RIF1 + .10, p_riffle), (UP0, p_bridge), (CAS1 + .06, p_bridge), (PUSH0 + .02, p_push),
        (PUSH1, p_push), (PUSH1 + .18, p_square), (SQ1, p_square), (REST, p_rest), (END + 1, p_rest)]


def hand_pose(s, t):
    for (t0, f0), (t1, f1) in zip(KEYS, KEYS[1:]):
        if t0 <= t <= t1:
            break
    a = f0(s, t)
    if f0 is f1:
        out = a
    else:
        b, k = f1(s, t), ease(t, t0, t1)
        hop = .07 * math.sin(math.pi * k)  # Parmaklar kartlarin icinden gecmesin
        out = {n: a[n].lerp(b[n], k) for n in "wfb"}
        out["t"] = [p.lerp(q, k) + Vector((0, 0, hop)) for p, q in zip(a["t"], b["t"])]
    f = lambda v: Vector((v.x * s, v.y, v.z))
    return f(out["w"]), f(out["f"]).normalized(), f(out["b"]), [f(p) for p in out["t"]]


# ---------------------------------------------------------------- modeller
def material(name, color, rough):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    return m


def active(ob):
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob


def blobs(points):
    """(merkez, yaricap, z-basiklik) kurelerini tek mesh yapar."""
    import bmesh
    bm = bmesh.new()
    for c, r, sq in points:
        bmesh.ops.create_icosphere(bm, subdivisions=2, radius=r,
                                   matrix=Matrix.Translation(c) @ Matrix.Diagonal((1, 1, sq, 1)))
    me = bpy.data.meshes.new("El")
    bm.to_mesh(me)
    bm.free()
    return me


def build_hand(side, mats):
    name = "Sag" if side == 1 else "Sol"
    ch = chains(side)
    # --- iskelet
    arm = bpy.data.objects.new("Iskelet" + name, bpy.data.armatures.new("Iskelet" + name))
    bpy.context.collection.objects.link(arm)
    active(arm)
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm.data.edit_bones
    rest = {}

    def bone(n, head, d, length, pole, parent):
        b = eb.new(n)
        b.head, b.tail = head, head + d * length
        m = frame(d, pole)
        b.align_roll(m.col[2])
        b.parent = eb[parent] if parent else None
        rest[n] = Matrix.Translation(head) @ m.to_4x4()
    bone("el", Vector((0, 0, 0)), Vector((0, 1, 0)), .6, Vector((0, 0, 1)), None)
    bone("kol", Vector((0, 0, 0)), Vector((0, -1, 0)), 1.2, Vector((0, 0, 1)), "el")
    pts, joints = [], []
    for n, (p, ls, r, d, pole) in ch.items():
        # Dinlenme durusunda hafif kivrik parmak
        q, parent, f = p.copy(), "el", 0
        z = frame(d, pole).col[2]
        for i, ln in enumerate(ls):
            dd = (d * math.cos(f) - z * math.sin(f)).normalized()
            bone(f"{n}{i + 1}", q, dd, ln, pole, parent)
            r0 = r * (1.02, .93, .84)[i]
            r1 = r * (.93, .84, .70)[i]
            steps = 18
            for k in range(steps):
                u = k / (steps - 1)
                bulge = 1 + .10 * max(0, 1 - abs(u) * 5) * (i > 0)
                end = ln - (r1 if i == 2 else 0)
                pts.append((q + dd * end * u, lerp(r0, r1, u) * bulge, 1))
            joints.append(q.copy())
            q, parent, f = q + dd * ln, f"{n}{i + 1}", f + .12
        if n != "bas":
            wr = Vector((p.x * .55, .05, 0))
            for k in range(28):
                u = k / 27
                pts.append((wr.lerp(p, u), lerp(.135, r * 1.12, u), .82))
    for x, y, zz, r in ((-.17, .30, -.05, .155), (-.22, .46, -.05, .13), (.17, .32, -.04, .15), (.19, .52, -.03, .13), (0, .5, -.02, .15)):
        pts.append((Vector((x * side, y, zz)), r, .85))
    for k in range(25):
        pts.append((Vector((0, -.0233 * k, 0)), lerp(.17, .185, k / 24), .82))
    for k in range(22):
        for x in (-.07, .07):
            pts.append((Vector((x, -.025 * k, 0)), .155, .85))
    bpy.ops.object.mode_set(mode="OBJECT")

    ob = bpy.data.objects.new("El" + name, blobs(pts))
    bpy.context.collection.objects.link(ob)
    active(ob)
    for kind, kw in (("REMESH", {"mode": "VOXEL", "voxel_size": .0125}),
                     ("SMOOTH", {"factor": .5, "iterations": 9}),
                     ("DECIMATE", {"ratio": .30})):
        md = ob.modifiers.new(kind, kind)
        for k, v in kw.items():
            setattr(md, k, v)
        bpy.ops.object.modifier_apply(modifier=md.name)
    me = ob.data
    # --- eklem kirisiklari ve tendonlar
    me.update()
    axes = []
    for n, (p, ls, r, d, pole) in ch.items():
        for i in (2, 3):
            m = rest[f"{n}{i}"]
            axes.append((m.to_translation(), m.to_3x3().col[1].copy(), m.to_3x3().col[2].copy(), r))
    moves = []
    for v in me.vertices:
        off = 0
        for q, along, up, r in axes:
            w = v.co - q
            if w.length < r * 1.7:
                a = w.dot(along)
                topside = max(0, v.normal.dot(up))
                for c in (-.028, 0, .026):                      # Ustte uc cizgi
                    off -= .0035 * topside * math.exp(-((a - c) / .0075) ** 2)
                off -= .0065 * max(0, -v.normal.dot(up)) * math.exp(-(a / .009) ** 2)
        if .25 < v.co.y < .95 and v.normal.z > .3:
            for n in FINGERS:
                px = FINGERS[n][0][0] * side * (.55 + .45 * v.co.y / .93)
                off += .007 * math.exp(-((v.co.x - px) / .028) ** 2) * v.normal.z * ease(v.co.y, .25, .6)
        moves.append(v.normal * off)
    for v, mv in zip(me.vertices, moves):
        v.co += mv
    me.update()
    # --- deri rengi (kose renkleri)
    col = me.color_attributes.new("Renk", "FLOAT_COLOR", "POINT")
    for v in me.vertices:
        p = v.co
        near = min((p - q).length for q in joints)
        red = max(0, 1 - near / .10) * (1 if v.normal.z > -.2 else .4)
        g = noise.fractal(p * 7 + Vector((side * 9, 0, 0)), .8, 2.1, 4)
        fine = noise.noise(p * 38)
        dirt = min(1, max(0, .25 + g * .75))
        base = Vector((.52, .335, .245)).lerp(Vector((.50, .215, .155)), red * .6)
        vein = abs(noise.noise(Vector((p.x * 5.5 + side * 3, p.y * 2.2, 4)))) if v.normal.z > .4 and .1 < p.y < .9 else 1
        base = base.lerp(Vector((.33, .29, .27)), .30 * max(0, 1 - vein / .05))
        base = base.lerp(Vector((.30, .17, .115)), dirt * .32) * (1 + .09 * fine)
        col.data[v.index].color = (*base, 1)
    me.color_attributes.active_color = col
    me.materials.append(mats["deri"])
    for p in me.polygons:
        p.use_smooth = True

    # --- agirliklar: kemik parcasina uzaklik
    segs = {b.name: (b.head_local.copy(), b.tail_local.copy()) for b in arm.data.bones}
    rad = {n + str(i + 1): c[2] for n, c in ch.items() for i in range(3)}
    groups = {n: ob.vertex_groups.new(name=n) for n in segs}
    raw = []
    for v in me.vertices:
        ws = {}
        for n, (a, b) in segs.items():
            ab = b - a
            u = min(1, max(0, (v.co - a).dot(ab) / ab.length_squared))
            d = (v.co - a - ab * u).length
            if n == "el":
                # Avuc genis: uzakligi govdeye gore say
                d = max(0, abs(v.co.x) - .24) + max(0, v.co.y - .80) + max(0, -v.co.y) * 1.2 + .03
            if n == "kol":
                d = max(0, v.co.y + .05) * 1.5 + .03
            if n in rad:
                d = max(.004, d / rad[n] * .06)
            ws[n] = 1 / (d + .012) ** 4
        # Yalnizca en yakin parmak etkiler; komsu parmak deriyi cekmesin.
        own = max((n for n in ws if n in rad), key=lambda n: ws[n])[:-1]
        ws = {n: q for n, q in ws.items() if n not in rad or n[:-1] == own}
        tot = sum(ws.values())
        raw.append({n: w / tot for n, w in ws.items()})
    near = [[] for _ in me.vertices]
    for e in me.edges:
        a, b = e.vertices
        near[a].append(b)
        near[b].append(a)
    for _ in range(22):                         # Eklemlerde ve parmak aralarinda yumusat
        old = raw
        raw = []
        for i, ws in enumerate(old):
            out = {n: w * .5 for n, w in ws.items()}
            for q in near[i]:
                for n, w in old[q].items():
                    out[n] = out.get(n, 0) + w * .5 / len(near[i])
            raw.append(out)
    for i, ws in enumerate(raw):
        best = sorted(ws.items(), key=lambda q: -q[1])[:4]
        tot = sum(w for _, w in best)
        for n, w in best:
            if w / tot > .01:
                groups[n].add([i], w / tot, "REPLACE")

    # --- tirnaklar ve kol agzi ayri parcalar
    parts = []
    for n, (p, ls, r, d, pole) in ch.items():
        m = rest[n + "3"]
        nm = blobs([(Vector((0, 0, 0)), 1, 1)])
        nail = bpy.data.objects.new("Tirnak", nm)
        nm.transform(m @ Matrix.Translation((0, ls[2] - r * .82, r * .56)) @ Matrix.Rotation(-.16, 4, "X")
                     @ Matrix.Diagonal((r * .52, r * .66, r * .17, 1)))
        nm.materials.append(mats["tirnak"])
        parts.append((nail, n + "3"))
    prof = [(.02, .235), (-.02, .265), (-.10, .262), (-.16, .285), (-.30, .275), (-.42, .305), (-.62, .30), (-.9, .335), (-1.4, .36), (-2.6, .42)]
    vs, fs, seg = [], [], 18
    for i, (y, r) in enumerate(prof):
        for a in range(seg):
            an = 2 * math.pi * a / seg
            w = 1 + .05 * noise.noise(Vector((math.cos(an) * 2, y * 6, math.sin(an) * 2)))
            vs.append((math.cos(an) * r * w, y - .12, math.sin(an) * r * .84 * w))
    for i in range(len(prof) - 1):
        for a in range(seg):
            b = (a + 1) % seg
            fs.append((i * seg + a, i * seg + b, (i + 1) * seg + b, (i + 1) * seg + a))
    sm = bpy.data.meshes.new("Kol")
    sm.from_pydata(vs, [], fs)
    sm.materials.append(mats["kumas"])
    parts.append((bpy.data.objects.new("KolAgzi", sm), "kol"))
    active(ob)
    for o, b in parts:
        bpy.context.collection.objects.link(o)
        for p in o.data.polygons:
            p.use_smooth = True
        ca = o.data.color_attributes.new("Renk", "FLOAT_COLOR", "POINT")
        for q in ca.data:
            q.color = (1, 1, 1, 1)
        o.vertex_groups.new(name=b).add(range(len(o.data.vertices)), 1, "REPLACE")
        o.select_set(True)
    bpy.ops.object.join()
    ob.parent = arm
    ob.modifiers.new("Iskelet", "ARMATURE").object = arm
    return arm, rest, ch


def animate_hand(arm, rest, ch, s, stats):
    # Sihirbaz seyirciye bakar: sag eli dunyada -X tarafinda.
    for pb in arm.pose.bones:
        pb.rotation_mode = "QUATERNION"
    parent = {b.name: (b.parent.name if b.parent else None) for b in arm.data.bones}
    prev = {}
    names = ["isaret", "orta", "yuzuk", "serce", "bas"]
    for fr in range(0, FRAMES + 1, 2):
        t = min(fr, FRAMES - 1) / FPS
        w, fwd, back, tips = hand_pose(s, t)
        hm = Matrix.Translation(w) @ frame(fwd, back).to_4x4()
        mats = {"el": hm}
        elbow = Vector((s * 1.45, 3.1, .75))
        d = (elbow - w).normalized()
        mats["kol"] = Matrix.Translation(w) @ frame(d, hm.to_3x3() @ Vector((0, 0, 1))).to_4x4()
        rot = hm.to_3x3()
        for n, tip in zip(names, tips):
            p, ls, r, _, pole = ch[n]
            base = hm @ p
            dirs, hinge, miss = solve(base, tip, ls, rot @ pole, .75 if n == "bas" else .62)
            if miss > .03:
                stats.append((round(miss, 3), round(t, 2), s, n))
            q = base
            for i, dd in enumerate(dirs):
                mats[f"{n}{i + 1}"] = Matrix.Translation(q) @ Matrix((hinge, dd, hinge.cross(dd))).transposed().to_4x4()
                q = q + dd * ls[i]
        for n, m in mats.items():
            par = parent[n]
            local = (rest[par].inverted() @ rest[n]) if par else rest[n]
            basis = local.inverted() @ ((mats[par].inverted() @ m) if par else m)
            pb = arm.pose.bones[n]
            q = basis.to_quaternion()
            if n in prev and prev[n].dot(q) < 0:
                q.negate()
            prev[n] = q
            pb.rotation_quaternion = q
            pb.keyframe_insert("rotation_quaternion", frame=fr)
            if not par:
                pb.location = basis.to_translation()
                pb.keyframe_insert("location", frame=fr)


def card_objects(mats):
    """Yalnizca .blend icinde izlemek icin; uygulama kartlar.bin kullanir."""
    n = 14
    for c in CARDS:
        vs = [(-L / 2 + L * i / n, y, 0) for i in range(n + 1) for y in (-W / 2, W / 2)]
        fs = [(2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1) for i in range(n)]
        me = bpy.data.meshes.new("Kart")
        me.from_pydata(vs, [], fs)
        me.materials.append(mats["kart"])
        ob = bpy.data.objects.new(f"Kart{c['m']:02d}", me)
        bpy.context.collection.objects.link(ob)
        ob.shape_key_add(name="Basis")
        up = ob.shape_key_add(name="Riffle", from_mix=False)
        dn = ob.shape_key_add(name="Kopru", from_mix=False)
        for key, th in ((up, TH_RIFFLE), (dn, -TH_BRIDGE)):
            for v, (x, y, _) in zip(key.data, vs):
                dx, dz = chord(x, 0, th / L)
                v.co = (dx, y, dz)
        for fr in range(0, FRAMES + 1, 4):
            x, y, z, a, kap, yaw = card_state(c, min(fr, FRAMES - 1) / FPS)
            ob.location = (x, y, z)
            ob.rotation_euler = (0, -a, yaw)
            up.value = max(0, kap * L / TH_RIFFLE)
            dn.value = max(0, -kap * L / TH_BRIDGE)
            ob.keyframe_insert("location", frame=fr)
            ob.keyframe_insert("rotation_euler", frame=fr)
            up.keyframe_insert("value", frame=fr)
            dn.keyframe_insert("value", frame=fr)


def main():
    os.makedirs(OUT, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.fps = FPS
    sc.frame_start, sc.frame_end = 0, FRAMES - 1
    data = array.array("f")
    low = 1
    for fr in range(FRAMES):
        for c in CARDS:
            st = card_state(c, fr / FPS)
            low = min(low, end_point(c, fr / FPS)[1], end_point(c, fr / FPS, False)[1])
            data.extend(st)
    with open(os.path.join(OUT, "kartlar.bin"), "wb") as f:
        data.tofile(f)
    jump = max(abs(data[i] - data[i - 52 * 6]) for i in range(52 * 6, len(data)))
    with open(os.path.join(OUT, "riffle.json"), "w") as f:
        json.dump({"fps": FPS, "kare": FRAMES, "sure": (FRAMES - 1) / FPS, "kart": 52, "alan": 6,
                   "L": L, "W": W, "T": T, "taraf": ORDER}, f)

    mats = {"deri": material("Deri", (1, 1, 1), .62), "tirnak": material("Tirnak", (.55, .37, .29), .28),
            "kumas": material("Kumas", (.022, .021, .024), .95), "kart": material("Kart", (.7, .7, .65), .5)}
    stats = []
    arms = []
    for s in (-1, 1):
        arm, rest, ch = build_hand(1 if s == -1 else -1, mats)
        animate_hand(arm, rest, ch, s, stats)
        arms.append(arm)
    bpy.ops.object.select_all(action="DESELECT")
    for a in arms:
        a.select_set(True)
        for o in a.children:
            o.select_set(True)
            print("UCGEN", o.name, sum(len(p.vertices) - 2 for p in o.data.polygons))
    bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, "eller.glb"), export_format="GLB", use_selection=True,
                              export_animations=True, export_vertex_color="ACTIVE", export_yup=True,
                              export_optimize_animation_size=True)
    card_objects(mats)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ROOT, "blender", "riffle.blend"))
    print("OZET en dusuk kart z", round(low, 4), "kareler arasi en buyuk sicrama", round(jump, 3))
    print("ULASAMAYAN", len(stats), sorted(stats, reverse=True)[:12])


main()
