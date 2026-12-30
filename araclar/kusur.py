"""Denetimden kalan kareleri tek tek yazar: python araclar/kusur.py <numara> [adim]"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import denetim as D  # noqa: E402

for r in D.check(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 1)[1]:
    bad = [(q["n"], round(float(q["denge"]), 2), "HAVADA" if q["havada"] else "", " ".join(str(x) for x in q["tutan"])) for q in r["gs"] if q["denge"] > .25 or q["havada"]]
    if bad or r["batma"] > D.BATMA:
        print(f"{r['t']:.2f} {r['batma'] * 100:.1f} {r['yer']}", *bad[:3])
