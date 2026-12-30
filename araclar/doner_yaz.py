"""Cozulen videodaki hareketi numaraya cevirir: once desteyi tutar, gercek hizda keser, sonra durur."""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import coz_doner as C  # noqa: E402
from kur import KEMIK, ease, pack_cards, rest_hand, rigid, save  # noqa: E402

ON, ARKA = 54, 54                    # Onceki ve sonraki bekleme (kare)
z = np.load(C.OUT)
i = np.clip(np.arange(-ON, C.N + ARKA), 0, C.N - 1)
n = len(i)
RA, pA, RB, pB = [z[k][i] for k in ("RA", "pA", "RB", "pB")]
mats = np.stack([z["M_" + k][i] for k in KEMIK], 1)
# Gercek destede kartlar bir araya tam oturmaz: ayrilinca hafif yelpaze, sonda duzelir
rnd = np.random.default_rng(9)
t = np.arange(n)
loose = (ease(t, ON + 12, ON + 40) - ease(t, ON + 160, ON + 176))[:, None, None]
mA, mB = [rnd.normal(0, 1, (26, 3)) * [.0035, .0035, .004] for _ in "AB"]
cards = np.concatenate([pack_cards(RB, pB, 0, mess=loose * mB), pack_cards(RA, pA, 26, mess=loose * mA)], 1)
# Eldeki her sey birlikte asagidan gelir, sonda geri iner
low = 1 - ease(t, 0, 48) + ease(t, n - 48, n - 1)
M = np.tile(np.eye(4), (n, 1, 1))
M[:, :3, 3] = np.array([-.06, .10, -.16]) * low[:, None] + np.array([0, 0, .006]) * np.sin(t / 60 * 2.1)[:, None]
cards, mats = rigid(cards, mats, M)
save("doner", cards, mats, np.tile(rest_hand("Sol"), (n, 1, 1, 1)))
