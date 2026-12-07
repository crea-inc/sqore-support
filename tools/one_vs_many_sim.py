#!/usr/bin/env python3
"""rules/one-vs-many.html の数値を出す検算。
1対多数ホールベスト(アプリ NigiriEngine.proBestHole と同じ): 毎ホール「1人の打数」と「残りのベスト打数」を比べ、
少ない側が勝ち。1人が勝てば 10pt×相手の人数を受け取り、負ければ同じだけ払う。同打数はキャリー
(上限3: 取ったホールの倍率は min(1+キャリー,3)、超えたぶんは次へ持ち越し)。バーディ等の加点は付けない。
打数は tools/point_sim.py と同じ分布。
使い方: python3 tools/one_vs_many_sim.py
"""
import sys, pathlib
import numpy as np
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import point_sim as ps

T = 100000
PT = 10
CAP = 3


def run(solo, field, seed=20261207):
    rng = np.random.default_rng(seed)
    S = ps.gen(rng, solo, T)
    F = np.stack([ps.gen(rng, l, T) for l in field])      # (人数, T, 18)
    best = F.min(0)
    win = S < best; lose = S > best; tie = S == best
    n = len(field)
    carry = np.zeros(T, dtype=np.int64); pts = np.zeros(T, dtype=np.int64)
    for h in range(18):
        pool = np.minimum(1 + carry, CAP)
        dec = ~tie[:, h]
        pts += np.where(win[:, h], 1, np.where(lose[:, h], -1, 0)) * PT * pool * n
        carry = np.where(dec, np.maximum(0, 1 + carry - CAP), carry + 1)
    return dict(win=win.sum(1).mean(), tie=tie.sum(1).mean(), lose=lose.sum(1).mean(),
                solo_pts=pts.mean(), solo_plus=(pts > 0).mean(), solo_avg=S.sum(1).mean(),
                best_avg=best.sum(1).mean())


if __name__ == "__main__":
    cases = [(80, (90, 90, 90)), (80, (100, 100, 100)), (80, (110, 110, 110)), (80, (90, 100, 110)),
             (90, (100, 100, 100)), (90, (110, 110, 110)), (100, (110, 110, 110)),
             (80, (90, 90)), (80, (100, 100)), (90, (100, 100)), (90, (110, 110)),
             (80, (90,)), (80, (100,))]
    for solo, field in cases:
        r = run(solo, field)
        print(solo, field, {k: round(float(v), 2) for k, v in r.items()})
