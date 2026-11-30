#!/usr/bin/env python3
"""rules/nigiri-handicap.html の数値を出す検算。
アプリ(NigiriEngine)のゲームハンデと同じ: 0.5打=打数を半打下げる(同点なら持ち主の勝ち)、
1打以上=毎ホール打数からハンデ分を引く(最少1打)。
打数は tools/point_sim.py と同じ分布。ホールマッチ(キャリーなし・加点なし)の1ホール勝敗で見る。
使い方: python3 tools/nigiri_handicap_sim.py
"""
import sys, pathlib
import numpy as np
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import point_sim as ps

T = 100000


def units(S, h):
    """半打単位。0.5打=-1、1打以上=整数打×2"""
    if h == 0.5:
        return S * 2 - 1
    return np.maximum(1, S - int(h)) * 2


def run(la, lb, h, seed=20261130):
    rng = np.random.default_rng(seed)
    A = ps.gen(rng, la, T); B = ps.gen(rng, lb, T)   # A=上手い人(ハンデなし), B=ハンデ持ち
    ua = A * 2; ub = units(B, h) if h else B * 2
    wa = (ua < ub).sum(1); wb = (ub < ua).sum(1); dr = (ua == ub).sum(1)
    return dict(
        avgA=A.sum(1).mean(), avgB=B.sum(1).mean(),
        hole_winA=wa.mean(), hole_winB=wb.mean(), hole_draw=dr.mean(),
        roundB=(wb > wa).mean(), roundA=(wa > wb).mean(), round_even=(wa == wb).mean(),
        netB=(np.maximum(1, B - int(h)).sum(1).mean() if h and h >= 1 else B.sum(1).mean()),
    )


if __name__ == "__main__":
    for la, lb in ((90, 100), (80, 100), (90, 110)):
        print("上手", la, "ハンデ持ち", lb)
        for h in (0, 0.5, 1):
            r = run(la, lb, h)
            print(" ハンデ", h, {k: round(float(v), 3) for k, v in r.items()})
    # ストローク勝負: 平均差をそのまま総打数ハンデ
    rng = np.random.default_rng(20261130)
    for la, lb, hc in ((90, 100, 10), (80, 100, 20), (90, 110, 20)):
        A = ps.gen(rng, la, T).sum(1); B = ps.gen(rng, lb, T).sum(1)
        print("ストローク", la, lb, "差", round(float((B - A).mean()), 2), "ハンデ", hc,
              "Bの勝ち", round(float((B - hc < A).mean()), 3), "Aの勝ち", round(float((B - hc > A).mean()), 3),
              "引分", round(float((B - hc == A).mean()), 3), "ハンデ無しBの勝ち", round(float((B < A).mean()), 3))
