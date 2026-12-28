"""Riffle karistirma ve kopru numarasi: iki iskeletli el ve 52 kart.

  blender -b --factory-startup --python-exit-code 1 --python blender/riffle.py

Yazdiklari:
  app/bodrum/eller.glb    iki el, iskelet animasyonuyla
  app/bodrum/kartlar.bin  her kare icin 52 kart: x, y, z, egim, bukulme, donus, burulma
  app/bodrum/riffle.json  sure, kare sayisi, olculer
  blender/riffle.blend    Blender'da acip izlemek icin sahne

Eller gercek bir elin taramasindan gelir (el_hazirla.py; Blender Human Base Meshes, Dan Ulrich, CC0).
Olcu: 1 birim = 10 cm. Seyirci -Y tarafinda, sihirbaz +Y tarafinda.
Hareket su videodaki gercek ellere bakilarak kuruldu (goruntu kopyalanmadi):
52Kards, Tabled Bridge Riffle Shuffle, https://www.youtube.com/watch?v=pG4gL5Z_z08
Kartlarin uzun kenari X boyunca uzanir. s=-1 seyircinin solu (sihirbazin sag eli).
"""
import array
import json
import math
import os
import random

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector, noise

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "app", "bodrum")
FPS, END = 60, 6.6
FRAMES = int(FPS * END) + 1
L, W, T = 0.88, 0.63, 0.003
OV = 0.07            # Her kartin orta cizgiyi gectigi miktar
TH_RIFFLE = 0.80     # Riffle'da bukulme acisi (radyan)
TWIST = 0.55         # Basparmagin yakin uzun kenari kaldirmasi: ic ucta burulma
TH_BRIDGE = 2.40     # Kopru kemerinin toplam acisi
rnd = random.Random(7)

# ---------------------------------------------------------------- zaman
GRIP, SPLIT, PLACED = 0.55, 0.90, 1.45
BENT, RIF0, RIF1 = 1.80, 1.90, 2.90
UP0, UP1 = 3.55, 3.82
CAS0, CAS1 = 3.98, 4.84
PUSH0, PUSH1 = 4.95, 5.25
SQ1, REST = 5.70, 6.25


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


def twist(t):
    return TWIST * ease(t, PLACED + .05, BENT)


def offset(t):
    """Iki yarinin orta noktadan uzakligi: kopru kurulurken uclar iceri itilir."""
    off = lerp(L / 2 - OV, .15, ease(t, UP0, UP1))
    off = lerp(off, .03, ease(t, CAS0, CAS1))
    return lerp(off, 0, ease(t, PUSH0, PUSH1))


def arch(t):
    """Kemer: egrilik ve dis uclarin yari acisi."""
    th = TH_BRIDGE * ease(t, UP0, UP1) * (1 - .18 * ease(t, CAS0, CAS1))
    return max(1e-4, th) / (L + 2 * offset(t)), max(1e-4, th) / 2


def arch_top(xp, t):
    """Kemerin ust yuzu, ortadan xp uzakta."""
    kap, half = arch(t)
    rel = ease(t, CAS1 - .05, CAS1 + .14)
    a = math.asin(min(.999, abs(xp) * kap))
    return max(0, (math.cos(a) - math.cos(half)) / kap) * (1 - rel) + 52 * T


def arch_end(t):
    """Dis ucun x'i; ilk kart masaya acilinca duz kartin boyu belirler."""
    kap, half = arch(t)
    return lerp(math.sin(half) / kap, L / 2 + offset(t), ease(t, CAS0 - .05, CAS0 + .10))


def card_state(c, t):
    """x, y, z, egim, bukulme, donus, burulma"""
    m, s, j, k = c["m"], c["s"], c["j"], c["k"]
    mess = ease(t, SPLIT, PLACED) * (1 - ease(t, PUSH0, SQ1 - .1))
    dy, yaw = c["dy"] * mess, c["yaw"] * mess * .6
    tilt = math.asin((m - j) * T / L)
    if t < PLACED:
        e = ease(t, SPLIT, PLACED)
        top = s == -1
        x = s * (L / 2 + .03) * (e if top else ease(t, SPLIT + .12, PLACED))
        z = lerp(k, j, e) * T + (.30 * math.sin(math.pi * e) if top else 0)
        a = (.16 * math.sin(math.pi * e)) if top else 0
        return x, dy, z, a, 0.0, yaw, 0.0
    if t < UP0:
        rel = RIF0 + (RIF1 - RIF0) * (m / 51)
        fall = ease(t, rel, rel + .075)
        give = (1 - .14 * math.exp(-max(0, rel - t) / .05)) * (1 - fall)
        x, z, a, kap = from_end(s, True, s * outer_x(t), j * T, tilt * fall, hold_theta(t) * give / L)
        return x, dy, z, a, kap, yaw, s * twist(t) * give
    # Kopru: iki yari tek bir kemerin uzerinde, uclar iceri itilir, sonra alttan basar basar duzlesir.
    up, off = ease(t, UP0, UP1), offset(t)
    kap, half = arch(t)
    rel = CAS0 + (CAS1 - CAS0) * (m / 51)
    q = min(1, max(0, (t - rel) / .13))
    keep = 1 - q * q
    u = s * off
    x = lerp(u, math.sin(u * kap) / kap + m * T * math.sin(u * kap) * up, keep)
    z = lerp((m + j) / 2 * T, m * T, up) + (math.cos(u * kap) - math.cos(half)) / kap * keep
    a = -u * kap * keep - s * tilt * (1 - up)
    st = [x, dy, z, a, -kap * keep, yaw, 0.0]
    st[2] += max(0, j * T * (1 - up) - min(card_point(st, e * L / 2, 0)[2] for e in (-1, 1)))
    return tuple(st)


def card_point(st, u, v):
    """Kartin (u, v) noktasinin dunyadaki yeri; uygulamadaki golgelendiriciyle ayni hesap."""
    x, y, z, a, kap, _, tw = st
    dx, dz = chord(u, a, kap)
    r = abs(tw) * min(1, max(0, .5 - math.copysign(1, tw) * u / L))
    d, h = y + v + W / 2, z + dz
    return x + dx, -W / 2 + d * math.cos(r) - h * math.sin(r), d * math.sin(r) + h * math.cos(r)


def lowest_held(s, t):
    """Basparmagin tuttugu en alttaki kart (yoksa en ustteki)."""
    mine = [c for c in CARDS if c["s"] == s]
    for c in mine:
        if t < RIF0 + (RIF1 - RIF0) * (c["m"] / 51):
            return c
    return mine[-1]


def end_point(c, t, inner=True):
    x, _, z = card_point(card_state(c, t), (L / 2) * (-c["s"] if inner else c["s"]), 0)
    return x, z


# ---------------------------------------------------------------- el olculeri
# Yerel eksen: +Y parmaklar, +Z elin sirti. Sag elde basparmak -X tarafinda.
# Eklemler taramadaki avuc cizgilerinden olculdu: kok, orta, uc eklem ve parmak ucu; sonra kalinlik.
JOINTS = {
    "isaret": ([(-.255, .76, -.02), (-.365, 1.16, -.03), (-.40, 1.37, -.085), (-.39, 1.62, -.165)], .098),
    "orta": ([(-.07, .80, .03), (-.09, 1.27, .037), (-.09, 1.515, -.033), (-.12, 1.76, -.11)], .105),
    "yuzuk": ([(.11, .77, .02), (.178, 1.21, .025), (.197, 1.42, -.055), (.19, 1.67, -.155)], .099),
    "serce": ([(.30, .73, -.015), (.49, 1.06, -.033), (.565, 1.21, -.068), (.62, 1.41, -.11)], .092),
    "bas": ([(-.22, .12, -.17), (-.47, .43, -.28), (-.63, .70, -.365), (-.725, .935, -.418)], .110),
}
NAIL = {"isaret": (-.16, .56, .81), "orta": (-.20, .43, .86), "yuzuk": (.12, .52, .83), "serce": (.40, .35, .84), "bas": (-.71, -.14, .69)}
FINGERS = ("isaret", "orta", "yuzuk", "serce")


def joints(n, side):
    return [Vector((x * side, y, z)) for x, y, z in JOINTS[n][0]]


def chains(side):
    """side=+1 sag el, -1 sol el (ayna). Kok, kemik boylari, kalinlik, ilk kemigin yonu, sirt yonu."""
    out = {}
    for n, (_, r) in JOINTS.items():
        q = joints(n, side)
        pole = Vector((NAIL[n][0] * side, NAIL[n][1], NAIL[n][2])) if n == "bas" else Vector((0, 0, 1))
        out[n] = (q[0], [(b - a).length for a, b in zip(q, q[1:])], r, (q[1] - q[0]).normalized(), pole)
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
    dist = min(max(.05, v.length), .975 * sum(ls))   # Yetismeyen parmak dumduz gerilmez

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


def natural(p, d):
    """Bilegi gercek eklem sinirlarina gore tasir ve cevirir; parmak uclari yerinde kalir.
    d: x, y, z, egim, donus, yatis. Degerler basparmak ~45, diger parmaklar ~70 dereceyi asmasin diye hesaplandi."""
    q = Quaternion((1, 0, 0), d[3]) @ Quaternion((0, 0, 1), d[4]) @ Quaternion((0, 1, 0), d[5])
    p["w"], p["f"], p["b"] = p["w"] + Vector(d[:3]), q @ p["f"].normalized(), q @ p["b"]
    return p


HOLD = ((.096, .172, .182, .255, -.220, .040), (.059, .109, .278, .439, -.090, -.054),
        (.003, .129, .244, .361, -.168, .032))      # deste, ayrilmis paket, son hizalama
RIFFLE = (.167, -.096, .328, .235, -.148, -.168)
BRIDGE = (.151, -.046, .092, .127, -.154, .007)


def open_hand(wrist, fwd, back):
    """Hafif kivrik, acik sol el: uclar elin kendi ekseninde dogal durusundan gelir."""
    p = pose(wrist, fwd, back, [(0, 0, 0)] * 5)
    hm = Matrix.Translation(p["w"]) @ frame(p["f"].normalized(), p["b"]).to_4x4()
    ch = chains(-1)
    for i, (n, a) in enumerate((("isaret", .10), ("orta", .16), ("yuzuk", .20), ("serce", .22), ("bas", .06))):
        q, ls, _, d, pole = ch[n]
        if n == "bas":
            d = Vector((.46, .86, .06)).normalized()
        z = frame(d, pole).col[2]
        q = q.copy()
        for ln in ls:
            q += (d * math.cos(a) - z * math.sin(a)) * ln
            a += .20 if n != "bas" else .16
        p["t"][i] = hm @ q
    return p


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
    d = HOLD[2] if t > PUSH0 else [lerp(a, b, e) for a, b in zip(HOLD[0], HOLD[1])]
    # Isaret parmagi destenin ustunde, digerleri uzak kenarda; parmak kalinligi kadar disarida.
    pile = lift + T * (52 if top or t > PUSH0 else lerp(52, 26, ease(t, SPLIT, SPLIT + .1)))
    if top:
        pile -= 26 * T * ease(t, lerp(SPLIT, PLACED, .5), PLACED)
    far = -W / 2 - .085
    return natural(pose((.54 + x * .35, .98, .40 + lift), (-.02, -1, -.02), (.10, .12, 1),
                [(.19 + x * .60, -.17, pile + .085), (.24 + x * .72, far, z + .03),
                 (.40 + x * .72, far + .01, z + .03), (.55 + x * .78, far + .10, max(.07, z + .03)),
                 (.21 + x * .30, W / 2 + .08, z + .04)]), d)


def p_riffle(s, t):
    """Basparmak yakin uzun kenari kaldirir, isaret kivrilip ustten bastirir, digerleri uzak kenarda durur."""
    low, topc = card_state(lowest_held(s, t), t), card_state([c for c in CARDS if c["s"] == s][-1], t)
    done = ease(t, RIF1 - .02, RIF1 + .14)
    side = lambda p, dy, dz: Vector((abs(p[0]), p[1] + dy, max(.055, p[2] + dz)))
    thumb = side(card_point(low, -s * .20, W / 2), .075, -.045)
    thumb = thumb.lerp(Vector((.46, W / 2 + .06, .075)), done)
    lift = hold_theta(t) / TH_RIFFLE * (1 - done)
    return natural(pose((.78, 1.00, .44 + .08 * lift), (-.20, -1, -.12), (.22, .10, 1),
                [side(card_point(topc, s * .02, -.06), 0, .095),
                 side(card_point(low, s * .06, -W / 2), -.085, .03),
                 side(card_point(low, s * .22, -W / 2), -.085, .03),
                 side(card_point(low, s * .38, -W / 2), -.075, .03), thumb]), RIFFLE)


def p_bridge(s, t):
    top, end = arch_top(0, t), arch_end(t)
    if s == 1:
        # Sol el: dis ucta duvar. Parmaklar uzanir, serce masaya yakin.
        return open_hand((end + .19, .92, .34), (-.05, -1, -.02), (1, 0, .10))
    # Sag el: ortadan bastirir. Isaret ustte kivrik, basparmak ve orta parmak iki uzun kenarda, serce dis ucta.
    z = lambda x: arch_top(x, t)
    return natural(pose((.70, .82, top + .40), (-.42, -1, -.26), (.30, -.10, 1),
                [(.05, -.05, top + .09), (.12, -W / 2 - .085, max(.07, z(.12) - .10)),
                 (.30, -W / 2 - .085, max(.06, z(.30) - .13)), (lerp(.47, end - .05, ease(t, UP0, UP1)), -W / 2 - .07, .075),
                 (.12, W / 2 + .08, max(.07, z(.12) - .09))]), BRIDGE)


def p_square(s, t):
    p = p_hold(s, END)
    tap = .035 * math.sin((t - PUSH1) / (SQ1 - PUSH1) * math.pi * 2) ** 2 if PUSH1 < t < SQ1 else 0
    for i in range(5):
        p["t"][i].y += tap * (-1 if i < 4 else 1)
    return p


KEYS = {s: [(0, p_rest), (.12, p_rest), (GRIP, p_hold), (PLACED, p_hold), (PLACED + .22, p_riffle),
            (RIF1 + .16, p_riffle), (UP0 - .04, p_bridge), (CAS1 + .14, p_bridge),
            (PUSH1 + .05, p_square), (SQ1, p_square), (REST, p_rest), (END + 1, p_rest)] for s in (-1, 1)}


def hand_pose(s, t):
    for (t0, f0), (t1, f1) in zip(KEYS[s], KEYS[s][1:]):
        if t0 <= t <= t1:
            break
    a = f0(s, t)
    if f0 is f1:
        out = a
    else:
        b, k = f1(s, t), ease(t, t0, t1)
        hop = .07 * math.sin(math.pi * k)  # Parmaklar kartlarin icinden gecmesin
        out = {n: a[n].lerp(b[n], k) for n in "wfb"}
        # Uclar elin kendi ekseninde gecis yapar; el donerken parmaklar buzulmez.
        hm = lambda p: Matrix.Translation(p["w"]) @ frame(p["f"].normalized(), p["b"]).to_4x4()
        ia, ib, m = hm(a).inverted(), hm(b).inverted(), hm(out)
        out["t"] = [m @ (ia @ p).lerp(ib @ q, k) + Vector((0, 0, hop)) for p, q in zip(a["t"], b["t"])]
        for q in out["t"]:
            q.z = max(q.z, .06)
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
    bends = []
    for n, (p, ls, r, d, pole) in ch.items():
        q, parent = joints(n, side), "el"
        for i in range(3):
            bone(f"{n}{i + 1}", q[i], (q[i + 1] - q[i]).normalized(), ls[i], pole, parent)
            parent = f"{n}{i + 1}"
        bends += q[:3]
    bpy.ops.object.mode_set(mode="OBJECT")

    src = np.load(os.path.join(ROOT, "blender", "el.npz"))
    co, quads = src["co"].astype(float), src["f"]
    quads = quads[(co[quads][:, :, 1] > -.27).all(1)]        # Gerisi kol agzinin icinde kalir
    used, quads = np.unique(quads, return_inverse=True)
    co, quads = co[used], quads.reshape(-1, 4)
    co[:, 0] *= side
    if side == -1:
        quads = quads[:, ::-1]
    me = bpy.data.meshes.new("El")
    me.from_pydata(co.tolist(), [], quads.tolist())
    ob = bpy.data.objects.new("El" + name, me)
    bpy.context.collection.objects.link(ob)
    active(ob)
    me.update()
    # --- deri rengi: avuc acik, eklem ve uclar pembe, cizgiler koyu, tirnaklar ayri
    near = [[] for _ in me.vertices]
    for e in me.edges:
        a, b = e.vertices
        near[a].append(b)
        near[b].append(a)
    # Taramada basparmak ile isaret arasindaki deri kendi icine katlaniyor; el kapaninca yarik gibi durur, duzlestir.
    fold = Vector((-.36 * side, .54, -.12))
    soft = [max(0, min(1, (.34 - (v.co - fold).length) / .20)) for v in me.vertices]
    for _ in range(40):
        pos = [v.co.copy() for v in me.vertices]
        for i, w in enumerate(soft):
            if w > 0:
                me.vertices[i].co = pos[i].lerp(sum((pos[q] for q in near[i]), Vector()) / len(near[i]), .6 * w)
    me.update()
    cav = [(sum((me.vertices[q].co for q in near[v.index]), Vector()) / max(1, len(near[v.index])) - v.co).dot(v.normal) / .03
           for v in me.vertices]
    for _ in range(2):
        cav = [.5 * c + .5 * sum(cav[q] for q in near[i]) / max(1, len(near[i])) for i, c in enumerate(cav)]
    tips = {n: joints(n, side) for n in JOINTS}
    col = me.color_attributes.new("Renk", "FLOAT_COLOR", "POINT")
    for v in me.vertices:
        p = v.co
        palm = ease(-v.normal.z, -.1, .6)
        red = max(0, 1 - min((p - q).length for q in bends) / .15) * (1 - .5 * palm)
        blush = max(0, 1 - min((p - q[3]).length for q in tips.values()) / .24)
        mott = noise.noise(p * 11 + Vector((3, side, 0)))
        fine = noise.noise(p * 38)
        g = noise.fractal(p * 6 + Vector((side * 9, 0, 0)), .8, 2.1, 4)
        base = Vector((.355, .205, .130)).lerp(Vector((.44, .245, .180)), palm)
        base = base.lerp(Vector((.40, .150, .105)), min(1, red * .45 + blush * .60))
        tan = max(0, 1 - min((p - q[1]).length for n, q in tips.items() if n != "bas") / .17) * (1 - palm)
        base = base.lerp(Vector((.235, .110, .060)), .55 * tan * (.7 + .6 * abs(fine)))      # Orta eklemlerin ustu daha esmer
        base = base.lerp(Vector((.47, .195, .145)), max(0, mott) * .35)
        vein = abs(noise.noise(Vector((p.x * 4.5 + side * 3, p.y * 1.8, 4)))) if v.normal.z > .4 and .05 < p.y < .75 else 1
        base = base.lerp(Vector((.30, .24, .215)), .28 * max(0, 1 - vein / .06))
        base = base.lerp(Vector((.27, .13, .085)), min(.6, max(0, cav[v.index]) * 5) + .10 * max(0, g)) * (1 + .06 * fine)
        for n, q in tips.items():
            up = Vector((NAIL[n][0] * side, NAIL[n][1], NAIL[n][2])).normalized()
            ax = (q[3] - q[2]).normalized()
            w = p - q[3]
            h, across = w.dot(ax), (w - ax * w.dot(ax) - up * w.dot(up)).length
            r = JOINTS[n][1]
            if -r * 1.25 < h < r * .35 and across < r * .62 and v.normal.dot(up) > .72:
                base = Vector((.52, .295, .245)) if h < r * .12 else Vector((.62, .51, .42))
        col.data[v.index].color = (*base, 1)
    me.color_attributes.active_color = col
    me.materials.append(mats["deri"])
    for p in me.polygons:
        p.use_smooth = True

    # --- agirliklar: kemik parcasina uzaklik
    segs = {b.name: (b.head_local.copy(), b.tail_local.copy()) for b in arm.data.bones}
    meta = [(Vector((c[0].x * .45, .0, -.02)), c[0]) for n, c in ch.items() if n != "bas"]   # Tarak kemikleri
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
                d = min((v.co - p - (q - p) * min(1, max(0, (v.co - p).dot(q - p) / (q - p).length_squared))).length for p, q in meta)
                d = max(0, d - .15) + max(0, -v.co.y) * 1.2 + .03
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
    web = [(v.co - fold).length < .38 for v in me.vertices]
    for step in range(90):                      # Eklemlerde az, basparmak ile isaret arasindaki deride cok yumusat
        old = raw
        raw = []
        for i, ws in enumerate(old):
            if step > 7 and not web[i]:
                raw.append(ws)
                continue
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

    # --- kol agzi ayri parca
    parts = []
    prof = [(.02, .235), (-.02, .265), (-.10, .262), (-.16, .285), (-.30, .275), (-.42, .305), (-.62, .30), (-.9, .335), (-1.4, .36), (-2.6, .42)]
    prof = [(y, r * (1.36 if y > -.5 else 1.26)) for y, r in prof]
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
            x, y, z, a, kap, yaw, _ = card_state(c, min(fr, FRAMES - 1) / FPS)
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
    jump = max(abs(data[i] - data[i - 52 * 7]) for i in range(52 * 7, len(data)))
    with open(os.path.join(OUT, "riffle.json"), "w") as f:
        json.dump({"fps": FPS, "kare": FRAMES, "sure": (FRAMES - 1) / FPS, "kart": 52, "alan": 7,
                   "L": L, "W": W, "T": T, "taraf": ORDER}, f)

    mats = {"deri": material("Deri", (1, 1, 1), .62), 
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


if __name__ == "__main__":
    main()
