"""Elde yapilan numaralar: tek elle kesme (Charlier), kart yayi, renk degistirme (Erdnase).

  blender -b --factory-startup --python-exit-code 1 --python blender/numaralar.py
  ... -- ara kes      bir tutusun bilek yerini yeniden arar, sonucu yazdirir (TUTUS sozlugune elle konur)

Eller riffle.py'deki iskelettir; burada yalnizca hareket uretilir. Yazdiklari, her numara icin:
  app/bodrum/<ad>.glb   iki iskeletin hareketi (deri yok, eller.glb'ye uygulanir)
  app/bodrum/<ad>.bin   her kare icin 52 kart: x, y, z, bukulme, dondurme (x, y, z, w)
  app/bodrum/<ad>.json  sure, kare sayisi

Deste ekseni: x kisa kenar (+x sol elin basparmak tarafi), y uzun kenar (-y seyirciye bakar), z destenin ustu.
"""
import array
import json
import math
import os
import random
import sys

import bpy
from mathutils import Matrix, Quaternion, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import riffle as R  # noqa: E402
from riffle import L, W, T, FPS, ease, lerp, frame, solve, chains  # noqa: E402

V, PI = Vector, math.pi
NAMES = ("isaret", "orta", "yuzuk", "serce", "bas")
HALF = 26 * T / 2          # Yari destenin yarim kalinligi
SAG, SOL = 1, -1           # Sihirbazin eli; sag el dunyada -x tarafinda


def span(t, *keys):
    """(an, deger) dizisinde yumusak gecis; deger sayi, Vector ya da Quaternion."""
    if t <= keys[0][0]:
        return keys[0][1]
    for (a, p), (b, q) in zip(keys, keys[1:]):
        if t <= b:
            k = ease(t, a, b)
            return p.slerp(q, k) if isinstance(p, Quaternion) else p + (q - p) * k
    return keys[-1][1]


def axes(up, near):
    """Destenin ust yonu ve sihirbaza bakan uzun ekseninden dondurme."""
    z = V(up).normalized()
    x = V(near).cross(z).normalized()
    return Matrix((x, z.cross(x), z)).transposed().to_quaternion()


class Frame:
    """Destenin yeri ve yonu."""
    def __init__(self, p, q):
        self.p, self.q = V(p), q

    def __call__(self, v):
        return self.p + self.q @ V(v)

    def mix(self, o, k):
        return Frame(self.p.lerp(o.p, k), self.q.slerp(o.q, k))


class Pose:
    """Bilek yeri, elin dondurmesi ve bes parmak ucu (dunyada)."""
    def __init__(self, w, q, tips):
        self.w, self.q, self.t = w, q, tips

    def local(self):
        i = self.q.inverted()
        return [i @ (p - self.w) for p in self.t]

    def mix(self, o, k, hop=0):
        w, q = self.w.lerp(o.w, k), self.q.slerp(o.q, k)
        return Pose(w, q, [w + q @ (a.lerp(b, k) + V((0, 0, hop * math.sin(PI * k)))) for a, b in zip(self.local(), o.local())])


def rest_pose(side):
    s = -side
    p = R.p_rest(s, 0)
    f = lambda v: V((v.x * s, v.y, v.z))
    return Pose(f(p["w"]), frame(f(p["f"]).normalized(), f(p["b"])).to_quaternion(), [f(q) for q in p["t"]])


def grip(name, fr, tips):
    """Destede aranmis bilek durusu; uclar deste ekseninde verilir."""
    g = TUTUS[name]
    q = Quaternion(g[3:7]).normalized()
    return Pose(fr(g[:3]), fr.q @ q, [fr(p) for p in tips])


# Bilek yeri ve dondurmesi (deste ekseninde), sonra uclarin kenar boyunca kaymasi. "ara" ile bulundu.
TUTUS = {
    "kes": (0.5525, 0.9463, -0.2149, -0.2076, 0.918, -0.3363, -0.034, 0.0067, -0.0584, -0.0414, -0.0006, 0.0289),
    "ust": (-0.3447, 0.4619, 0.8379, 0.0868, 0.1323, 0.2218, -0.9622, 0.0305, 0.0056, -0.0002, -0.0275, 0.0243),
    "ort": (-0.0196, 1.0263, 0.4495, -0.0048, 0.0208, -0.107, -0.994, 0.0421, 0.002, -0.0046, -0.0405, 0.0017),
}


def shifted(name, tips, axis=1):
    out = []
    for p, d in zip(tips, TUTUS[name][7:] or (0,) * 5):
        p = V(p)
        p[axis] += d
        out.append(p)
    return out


# ================================================================ tek elle kesme
class Kes:
    """Alt yari avuca duser, isaret parmagi onu basparmaga kadar iter, ust yari altina kayar."""
    ad, sure = "kes", 4.2
    A0, A1, B1, C0, C1, D0, D1, E1 = .95, 1.22, 1.92, 1.98, 2.14, 2.20, 2.62, 2.92
    H = .35

    def deck(self, t):
        up = span(t, (0, 0), (.75, 1), (2.95, 1), (3.8, 0))
        bob = -.035 * math.exp(-max(0, t - self.E1) / .12) * math.sin(max(0, t - self.E1) * 22)
        p = V((.30, -.02, .66)).lerp(V((.12, -.12, .86)), up) + V((0, 0, bob))
        q = Quaternion((1, 0, 0), math.radians(lerp(6, 12, up))) @ Quaternion((0, 1, 0), math.radians(lerp(-4, 4, up)))
        return Frame(p, q)

    def __init__(self):
        self.top, self.peak = 9, 0
        for i in range(400):                    # Ust yarinin en cok kalktigi an
            t = lerp(self.A1, self.C0, i / 399)
            a = self.packs(t)[0][1]
            if a > self.peak:
                peak, top = a, t
                self.peak = peak
        self.top = top

    @staticmethod
    def push(v):
        """Kalkan kenar v'deyken ust yarinin acisi."""
        if v.length > W + .03:
            return 0.0
        return max(0, math.atan2(v.y, v.x) + HALF / max(.12, v.length) * (1 - ease(v.length, W * .8, W)))

    def packs(self, t):
        """Iki yarinin deste eksenindeki orta noktasi (x, z) ve acisi. Aci: basparmak kenari yukari ise arti."""
        s, P = self, V((-W / 2, 0))
        d = lambda a: V((math.cos(a), math.sin(a)))
        low = -math.asin((s.H - HALF) / W)
        give = span(t, (s.A0, 0), (s.B1, .07), (s.D0, .07), (s.D1, 0))
        # B: once parmak kenarinda, sonra avuctaki kenarinda doner
        fb = span(t, (s.A0, 0), (s.A1, low), (s.A1 + .04, low), (s.B1, math.radians(-97)), (s.D0, math.radians(-97)), (s.D1, low))
        pb = P + V((0, -HALF)) + d(fb) * W / 2
        pal = V((-W / 2 + W * math.cos(low), -s.H))
        if t > s.A1:
            pal = pal.lerp(V((W / 2, -s.H)), ease(t, s.A1, s.B1)) + V((0, .075 * ease(t, s.D0, s.D1)))
            pb = pal - d(fb) * W / 2
        # A: B'nin kalkan kenari onu yukari iter; kenar gecince avuca duser
        pa0 = P + V((-give, HALF))
        fa = 0.0
        if s.A1 < t < s.top:
            fa = s.push(pal - d(fb) * (W + .01) - pa0)
        elif t >= s.top:
            k = min(1, max(0, (t - s.C0) / (s.C1 - s.C0)))
            fa = lerp(s.peak, low, k * k)
        pa = pa0 + d(fa) * W / 2
        k = ease(t, s.D1 - .06, s.E1)
        if k:
            fa, fb = lerp(fa, 0, k), lerp(fb, 0, k)
            pa = pa.lerp(V((0, -HALF)), k)
            n = V((-math.sin(fa), math.cos(fa)))
            pb = pb.lerp(V((0, HALF)), k)
            gap = (pb - pa).dot(n)
            pb += n * max(0, 2 * HALF - gap)
        return (pa, fa), (pb, fb)

    def cards(self, t):
        fr, (a, b) = self.deck(t), self.packs(t)
        out = []
        for i in range(52):
            (p, f), j = (b, i) if i < 26 else (a, i - 26)
            q = Quaternion((0, 1, 0), -f)
            loose = .012 * math.sin(i * 2.4) * (ease(t, self.A0, self.A1) - ease(t, self.D1, self.E1))
            v = V((p.x, 0, p.y)) + q @ V((loose, loose * .8, (j - 12.5) * T))
            out.append((fr(v), fr.q @ q, 0.0))
        return out

    def boxes(self, t):
        return [(Matrix.LocRotScale(V((p.x, 0, p.y)), Quaternion((0, 1, 0), -f), None), (W / 2, L / 2, HALF)) for p, f in self.packs(t)]

    def left_tips(self, t):
        s = self
        (pa, fa), (pb, fb) = self.packs(t)

        def on(p, f, x, n):
            c, e = math.cos(f), math.sin(f)
            return V((p.x + x * c - n * e, p.y + x * e + n * c))
        edge = W / 2 + .095
        A = lambda x, n: on(pa, fa, x, n)
        B = lambda x, n: on(pb, fb, x, n)
        # Basparmak: destede, sonra yalniz ustteki yarida, sonra kalkan yarinin kenarinda, sonra onu yatirir
        thumb = span(t, (0, V((edge, 0))), (s.A0 - .1, V((edge, 0))), (s.A0 + .06, A(edge, .05)), (s.B1 - .14, A(edge, .05)),
                     (s.C0, B(-edge, .02)), (s.D0, B(-edge, .02)), (s.D0 + .14, B(-W / 2 + .06, HALF + .12)),
                     (s.D1, B(.12, HALF + .12)), (s.E1 + .1, V((edge, 0))))
        under = V((-.02, -2 * HALF - .10))
        ix = span(t, (0, under), (s.A0, under), (s.A1, B(-.06, -HALF - .10)), (s.B1, B(-.04, -HALF - .10)), (s.C1, B(.0, -HALF - .10)),
                  (s.D0 + .16, V((.20, -s.H - .22))), (s.D1, V((.0, -s.H - .05))), (s.E1 + .05, under))
        out = -W / 2 - .09 - span(t, (s.A0, 0), (s.B1, .07), (s.D0, .07), (s.D1, 0))
        lift = span(t, (s.A0, 0), (s.A0 + .1, .015), (s.D1, 0))
        return shifted("kes", [(ix.x, -.30, ix.y), (out, -.14, lift), (out, .08, lift), (out + .01, .29, lift - .01), (thumb.x, -.04, thumb.y)])

    def hands(self, t):
        rest = rest_pose(SAG)
        breathe = .012 * math.sin(t * 2.1)
        rest.w.z += breathe
        return {SOL: grip("kes", self.deck(t), self.left_tips(t)), SAG: rest}

    ARA = {"kes": dict(side=SOL, w=(.50, .45, -.45), f=(-.75, -.65, .05), b=(0, 0, -1), axis=1,
                       at=(.5, 1.22, 1.45, 1.7, 1.92, 2.18, 2.45, 3.1), lims=(100, 85, 85, 85, 50), side_lim=(20, 14, 14, 16))}


# ================================================================ kart yayi
class Yay:
    """Sag el desteyi iki kisa kenarindan sikar, kartlar parmaklardan kurtulup sol ele ucar."""
    ad, sure = "yay", 4.6
    G, UP, S0, S1, TAP0, TAP1, OUT = .55, 1.10, 1.22, 1.96, 2.70, 3.10, 3.80
    KAP = -1.45
    HOLDQ = axes((0, -.12, 1), (0, 1, .1))

    def __init__(self):
        rnd = random.Random(5)
        self.rel = [lerp(self.S0, self.S1, (i / 51) ** .93) + rnd.uniform(-.004, .004) for i in range(52)]
        self.fly = [rnd.uniform(.238, .258) for _ in range(52)]
        self.mess = [(rnd.uniform(-.035, .035), rnd.uniform(-.05, .05), rnd.uniform(-.09, .09)) for _ in range(52)]
        self.wob = [(rnd.uniform(-.13, .13), rnd.uniform(-.12, .12), rnd.uniform(0, 6)) for _ in range(52)]

    def left(self, t):
        home = Frame((.16, -.10, .74), self.HOLDQ)
        near = Frame((.34, -.10, .60), axes((-.30, -.10, 1), (0, 1, .05)))
        wide = Frame((.86, -.12, .50), axes((-.42, -.12, 1), (.05, 1, .05)))
        if t < self.S0:
            return home.mix(near, ease(t, self.G + .1, self.UP))
        if t < self.TAP0 - .3:
            return near.mix(wide, ease(t, self.S0, self.S0 + .62))
        return wide.mix(home, ease(t, self.TAP0 - .42, self.TAP0))

    def right(self, t):
        """Sag elin tuttugu destenin cercevesi."""
        near = Frame((-.20, -.14, 1.02), axes((-.45, -.22, .85), (-.05, 1, .15)))
        wide = Frame((-.86, -.16, 1.34), axes((-.72, -.30, .62), (-.05, 1, .18)))
        if t < self.S0:
            return self.left(self.G).mix(near, ease(t, self.G + .05, self.UP))
        if t < self.S1 + .1:
            return near.mix(wide, ease(t, self.S0, self.S0 + .62))
        return wide.mix(self.left(self.TAP0), ease(t, self.S1 + .12, self.TAP0))

    def kap(self, t):
        return self.KAP * span(t, (self.UP - .22, 0), (self.S0, 1), (self.S1, 1), (self.S1 + .15, 0))

    def cards(self, t):
        out, le, ri = [], self.left(t), self.right(t)
        sq = 1 - ease(t, self.TAP0, self.TAP1 - .1)
        for i in range(52):
            z, rel, land = (i - 25.5) * T, self.rel[i], self.rel[i] + self.fly[i]
            mx, my, mw = self.mess[i]
            if t <= self.G:
                out.append((le((0, 0, z)), le.q, 0.0))
            elif t <= rel:
                fan = .055 * ease(t, self.UP - .2, self.S0) * (i / 51 - .5)       # Sikilan destenin kenari hafif kayar
                out.append((ri((fan, 0, z)), ri.q, self.kap(t)))
            elif t < land:
                a, b = self.right(rel), self.left(land)
                k = (t - rel) / (land - rel)
                p0, p1 = a((0, 0, z)), b((mx, my, z))
                p = p0.lerp(p1, k) + V((0, 0, .5 * 98 * (land - rel) ** 2 * k * (1 - k)))
                u, v, ph = self.wob[i]
                env = math.sin(PI * k)
                q = a.q.slerp(b.q @ Quaternion((0, 0, 1), mw), k) @ Quaternion((0, 1, 0), u * env) @ Quaternion((1, 0, 0), v * env)
                dt = t - rel
                kap = self.KAP * math.exp(-dt / .055) * math.cos(dt * 48) + .35 * env * math.sin(ph + dt * 30)
                # Duzlesen kartin ortasi asagi iner; uclari elde kalan desteyi delmez
                p += q @ V((0, 0, -(kap - self.KAP) * L * L / 8 - .02 * min(1, dt / .02))) * (1 - k) ** .5
                out.append((p, q, kap))
            else:
                hit = math.exp(-(t - land) / .03)
                out.append((le((mx * sq, my * sq, z + .02 * hit)), le.q @ Quaternion((0, 0, 1), mw * sq), .2 * hit))
        return out

    def right_tips(self, t):
        h = self.kap(t) * L / 4
        y = L / 2 * (math.sin(h) / h if abs(h) > 1e-4 else 1)
        k = h * 2
        z = L / 2 * math.sin(h) * (1 if abs(h) > 1e-4 else 0)      # Uclar asagi kivrilir
        done = ease(t, self.S1 - .1, self.S1 + .15) - ease(t, self.TAP0 - .25, self.TAP0)
        tap = .05 * math.sin(PI * 2 * ease(t, self.TAP0, self.TAP1)) ** 2
        y += .02 + tap - .06 * done
        nz = z - .02 + .03 * k
        return shifted("ust", [(.19, -y - .08, nz), (.05, -y - .09, nz), (-.09, -y - .085, nz), (-.22, -y - .06, nz), (.06, y + .095, nz)], 0)

    def catch_tips(self, o):
        """o: 0 desteyi tutar, 1 avuc acik, kartlari bekler"""
        a = shifted("kes", [(-.02, -.30, -2 * HALF - .10), (-W / 2 - .09, -.14, 0), (-W / 2 - .09, .08, 0), (-W / 2 - .08, .29, -.01), (W / 2 + .095, -.04, 0)])
        b = [(-.26, -.40, -.20), (-.56, -.30, -.16), (-.60, -.04, -.17), (-.55, .24, -.17), (.58, -.22, .03)]
        return [p.lerp(V(q), o) for p, q in zip(a, b)]

    def hands(self, t):
        g, o, e = self.G, self.OUT, self.TAP1
        op = ease(t, g + .08, self.UP) - ease(t, self.S1 + .05, self.TAP0 - .1)
        left = grip("kes", self.left(t), self.catch_tips(op))
        # Kartlar carptikca el hafif geri gider
        hit = sum(math.exp(-(t - r - f) / .05) for r, f in zip(self.rel, self.fly) if t > r + f)
        kick = V((.004, 0, -.006)) * min(4, hit)
        left.w += kick
        left.t = [p + kick for p in left.t]
        rest = rest_pose(SAG)
        if t < g:
            hold = grip("ust", self.left(t), self.right_tips(t))
            right = rest.mix(hold, ease(t, .02, g), .12)
        elif t < e:
            right = grip("ust", self.right(t) if t < self.TAP0 else self.left(t), self.right_tips(t))
        else:
            right = grip("ust", self.left(t), self.right_tips(e)).mix(rest, ease(t, e, o), .12)
        return {SOL: left, SAG: right}

    def boxes(self, t):
        return [(Matrix.Identity(4), (W / 2, L / 2 * .97, 2 * HALF))]

    ARA = {"ust": dict(side=SAG, w=(-.12, .78, .52), f=(.02, -1, -.25), b=(0, -.25, 1), axis=0,
                       at=(.55, 1.05, 1.3, 1.9), lims=(85, 85, 85, 85, 50), side_lim=(16, 12, 12, 16))}


# ================================================================ renk degistirme
class Renk:
    """Erdnase: parmaklar ustteki karti ileri iter, avucun dibi ikinciyi geri ceker ve en uste getirir."""
    ad, sure = "renk", 4.8
    IN, P0, P1, Q0, Q1, F0, F1, OFF, END = 1.25, 1.30, 1.55, 1.62, 2.05, 2.18, 2.55, 2.70, 3.45
    BACK = .74

    def deck(self, t):
        up = span(t, (0, .75), (.6, 1), (3.5, 1), (4.5, .75))
        q = Quaternion((1, 0, 0), math.radians(46 * up)) @ Quaternion((0, 1, 0), math.radians(3))
        return Frame((.12, -.12, lerp(.70, .86, up)), q)

    def slide(self, t):
        """Ustteki kartin, ikinci kartin ve elin uzun kenar boyunca kaymasi (+ sihirbaza dogru)."""
        s = self
        first = span(t, (s.P0, 0), (s.P1, -.20), (s.F1, -.20), (s.OFF, 0))
        second = span(t, (s.Q0, 0), (s.Q1, s.BACK), (s.F0, s.BACK), (s.F1, 0))
        hand = span(t, (s.P0, 0), (s.P1, -.20), (s.Q0, -.16), (s.Q1, s.BACK - .16), (s.F0, s.BACK - .16), (s.F1, -.14), (s.OFF, .02))
        return first, second, hand

    def cards(self, t):
        fr = self.deck(t)
        first, second, _ = self.slide(t)
        over = ease(t, self.Q1 - .04, self.F0)
        flip = Quaternion((0, 1, 0), PI)
        out = []
        for i in range(52):
            z, y = (i - 25.5) * T, 0
            if i == 51:
                y, z = first, z - T * over
            if i == 50:
                y, z = second, z + T * over + .006 * math.sin(PI * ease(t, self.Q1, self.F1))
            out.append((fr((0, y, z)), fr.q @ flip, 0.0))
        return out

    def right_tips(self, y):
        z = 2 * HALF + .085
        return shifted("ort", [(.14, -.40 + y, z), (.0, -.47 + y, z), (-.13, -.42 + y, z), (-.26, -.28 + y, z), (.43, .10 + y, .06)], 0)

    def hands(self, t):
        s, fr, y = self, self.deck(t), self.slide(t)[2]
        far = Frame(fr((0, 0, 0)), fr.q)
        far.p = fr((0, y, 0))
        cover = grip("ort", far, self.right_tips(0))
        rest = rest_pose(SAG)
        if t < s.IN:
            right = rest.mix(cover, ease(t, .45, s.IN), .10)
        elif t > s.OFF:
            right = cover.mix(rest, ease(t, s.OFF, s.END), .10)
        else:
            right = cover
        left = grip("kes", fr, Yay.catch_tips(None, 0))
        return {SOL: left, SAG: right}

    def boxes(self, t):
        return [(Matrix.Identity(4), (W / 2, L / 2, 2 * HALF))]

    ARA = {"ort": dict(side=SAG, w=(-.05, .62, .30), f=(.05, -1, -.05), b=(0, 0, 1), axis=0,
                       at=(1.3,), lims=(40, 40, 40, 45, 45), side_lim=(12, 10, 10, 14))}


# ================================================================ bilek arama
def search(tr, name, seed=3, n=1500):
    o = tr.ARA[name]
    side, rnd = o["side"], random.Random(seed)
    ch, nat = chains(side), dict(zip(NAMES, (-7, -1, 5, 13, 0)))
    q0 = frame(V(o["f"]).normalized(), V(o["b"])).to_quaternion()
    tipfn = {"kes": lambda t: tr.left_tips(t), "ust": lambda t: tr.right_tips(t), "ort": lambda t: tr.right_tips(0)}[name]
    TUTUS[name] = (0,) * 7 + (0,) * 5
    data = [(t, tipfn(t), [(m.inverted(), h) for m, h in tr.boxes(t)]) for t in o["at"]]

    def depth(p, r, box):
        inv, h = box
        q = inv @ p
        d = V([max(0, abs(a) - b) for a, b in zip(q, h)]).length
        return max(0, r - d)

    def cost(D, show=False):
        w = V(o["w"]) + V(D[:3])
        q = Quaternion((1, 0, 0), D[3]) @ Quaternion((0, 1, 0), D[4]) @ Quaternion((0, 0, 1), D[5]) @ q0
        hm = Matrix.LocRotScale(w, q, None)
        rot, inv, tot = q.to_matrix(), q.inverted(), 0
        for t, tips, boxes in data:
            c, line = 0, []
            for i, f in enumerate(NAMES):
                p, ls, r, d, pole = ch[f]
                tip = tips[i].copy()
                tip[o["axis"]] += D[6 + i]
                base = hm @ p
                dirs, _, miss = solve(base, tip, ls, rot @ pole, .75 if f == "bas" else .62)
                loc = inv @ dirs[0]
                fl = math.degrees(dirs[0].angle(dirs[1]))
                sd = abs(math.degrees(math.asin(max(-1, min(1, loc.x)))) * side - nat[f])
                dev = math.degrees(loc.angle(d))
                c += (max(0, fl - o["lims"][i]) / (7 if f == "bas" else 10)) ** 2 + (max(0, dev - (42 if f == "bas" else 80)) / 8) ** 2 + (max(0, miss - .015) * 40) ** 2
                if i < 4:
                    c += (max(0, sd - o["side_lim"][i]) / 6) ** 2
                pen, a = 0, base
                for k, dd in enumerate(dirs):
                    for u in (.3, .65, 1) if k < 2 else (.3,):
                        pen = max(pen, max(depth(a + dd * ls[k] * u, r * .85, b) for b in boxes))
                    a = a + dd * ls[k]
                c += (pen * 30) ** 2
                line.append(f"{f[:3]} b{fl:.0f} y{sd:.0f} k{dev:.0f} m{miss:.2f} g{pen:.2f}")
            pp = 0
            for x in (-.28, 0, .28):
                for y in (.12, .42, .74):
                    pp = max(pp, max(depth(hm @ V((x, y, -.02)), .17, b) for b in boxes))
            c += (pp * 30) ** 2
            tot += c
            if show:
                print("  t", t, round(c, 2), "|".join(line), f"avuc {pp:.2f}")
        reg = sum((v / k) ** 2 for v, k in zip(D, (.4, .4, .4, .7, .7, .7) + (.10,) * 5))
        return tot / len(data) + .35 * reg

    best, bc = None, 1e9
    for go in range(3):
        cur = [rnd.gauss(0, .1 * go) for _ in range(6)] + [0] * 5
        c, st = cost(cur), [.12] * 3 + [.2] * 3 + [.05] * 5
        for it in range(n):
            k = max(.04, .985 ** (it / 8))
            D = [v + rnd.gauss(0, 1) * s * k * (rnd.random() < .45) for v, s in zip(cur, st)]
            e = cost(D)
            if e < c:
                cur, c = D, e
        print("deneme", go, round(c, 2))
        if c < bc:
            best, bc = cur, c
    cost(best, True)
    q = Quaternion((1, 0, 0), best[3]) @ Quaternion((0, 1, 0), best[4]) @ Quaternion((0, 0, 1), best[5]) @ q0
    print("SONUC", f'"{name}": {tuple(round(v, 4) for v in (*(V(o["w"]) + V(best[:3])), *q, *best[6:]))},')


# ================================================================ yazma
def keyframes(tr, arms, stats):
    for side, (arm, rest, ch) in arms.items():
        arm.animation_data_clear()
        for pb in arm.pose.bones:
            pb.rotation_mode = "QUATERNION"
        parent = {b.name: (b.parent.name if b.parent else None) for b in arm.data.bones}
        prev, n = {}, round(tr.sure * FPS)
        elbow = V((-side * 1.45, 3.1, .75))
        for fr in range(n + 1):
            p = tr.hands(min(fr, n) / FPS)[side]
            hm = Matrix.LocRotScale(p.w, p.q, None)
            rot = p.q.to_matrix()
            mats = {"el": hm, "kol": Matrix.Translation(p.w) @ frame((elbow - p.w).normalized(), rot @ V((0, 0, 1))).to_4x4()}
            for f, tip in zip(NAMES, p.t):
                b, ls, r, _, pole = ch[f]
                q = hm @ b
                dirs, hinge, miss = solve(q, tip, ls, rot @ pole, .75 if f == "bas" else .62)
                if miss > .03:
                    stats.append((round(miss, 3), round(fr / FPS, 2), side, f))
                for i, dd in enumerate(dirs):
                    mats[f"{f}{i + 1}"] = Matrix.Translation(q) @ Matrix((hinge, dd, hinge.cross(dd))).transposed().to_4x4()
                    q = q + dd * ls[i]
            for name, m in mats.items():
                par = parent[name]
                local = (rest[par].inverted() @ rest[name]) if par else rest[name]
                basis = local.inverted() @ ((mats[par].inverted() @ m) if par else m)
                pb, q = arm.pose.bones[name], basis.to_quaternion()
                if name in prev and prev[name].dot(q) < 0:
                    q.negate()
                prev[name] = q
                pb.rotation_quaternion = q
                pb.keyframe_insert("rotation_quaternion", frame=fr)
                if not par:
                    pb.location = basis.to_translation()
                    pb.keyframe_insert("location", frame=fr)


def write(tr, arms):
    n = round(tr.sure * FPS) + 1
    base = Quaternion((0, 0, 1), PI / 2)               # Kartin uzun kenari destenin y ekseni
    data, prev, low, jump, last = array.array("f"), [None] * 52, 9, 0, None
    for fr in range(n):
        now = tr.cards(fr / FPS)
        for i, (p, q, kap) in enumerate(now):
            q = q @ base
            if prev[i] and prev[i].dot(q) < 0:
                q.negate()
            prev[i] = q
            low = min(low, p.z)
            data.extend((*p, kap, q.x, q.y, q.z, q.w))
        if last:
            jump = max(jump, max((a[0] - b[0]).length for a, b in zip(now, last)))
        last = now
    path = os.path.join(R.OUT, tr.ad)
    with open(path + ".bin", "wb") as f:
        data.tofile(f)
    with open(path + ".json", "w") as f:
        json.dump({"fps": FPS, "kare": n, "sure": (n - 1) / FPS, "kart": 52, "alan": 8, "L": L, "W": W, "T": T}, f)
    stats = []
    bpy.context.scene.frame_start, bpy.context.scene.frame_end = 0, n - 1
    keyframes(tr, arms, stats)
    bpy.ops.object.select_all(action="DESELECT")
    for arm, _, _ in arms.values():
        arm.select_set(True)
    bpy.ops.export_scene.gltf(filepath=path + ".glb", export_format="GLB", use_selection=True, export_animations=True,
                              export_yup=True, export_optimize_animation_size=True)
    print("OZET", tr.ad, "en dusuk kart", round(low, 3), "kare basi en buyuk yol", round(jump, 3),
          "ulasamayan", len(stats), sorted(stats, reverse=True)[:8])


TRICKS = {c.ad: c for c in (Kes, Yay, Renk)}


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if args[:1] == ["ara"]:
        tr = next(c for c in TRICKS.values() if args[1] in c.ARA)()
        for k in args[2:]:
            k, v = k.split("=")
            setattr(tr, k, float(v)) if k != "seed" else None
        if "H" in "".join(args[2:]):
            tr.__init__()
        return search(tr, args[1], next((int(a[5:]) for a in args if a.startswith("seed=")), 3))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.render.fps = FPS
    arms = {}
    for side in (SAG, SOL):
        arm, rest, ch = R.build_hand(side, {n: R.material(n, (1, 1, 1), .6) for n in ("deri", "kumas")})
        arms[side] = (arm, rest, ch)
    for name in args or TRICKS:
        write(TRICKS[name](), arms)


if __name__ == "__main__":
    main()
