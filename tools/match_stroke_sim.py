#!/usr/bin/env python3
"""rules/match-vs-stroke.html の数値を出す検算。

- マッチプレー: ホールごとに少ない方が1ホール取る(同数は引き分け)。取ったホール数の差が「アップ」。
  残りホール数より差が大きくなった時点で決着(例: 3アップ・残り2ホール=「3&2」)。差==残りホール数 は「ドーミー」。
- ストロークプレー: 合計打数の少ない方の勝ち。
- SQOREの対応: ホールマッチ(キャリーなし・バーディ等の加点なし・1ホール10pt)=取ったホール数の差×10pt、
  ストローク勝負=打数差×1打pt、ナッソー=前半・後半・トータルの3本(合計打数で判定・1本10pt)。
  いずれも NigiriEngine(holeMatchHole / strokeSegmentPoint / fbtSegmentPoint)と同じ式。
打数は tools/point_sim.py と同じ分布。ここではハンデなし。
使い方: python3 tools/match_stroke_sim.py
"""
import sys, pathlib
import numpy as np
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import point_sim as ps

PARS = ps.PARS


def match(a, b):
    """マッチの経過。戻り値: (終了ホール, Aのアップ数(負ならBがアップ), 各ホール後のアップ数のリスト)"""
    up = 0; hist = []
    for h in range(18):
        up += int(a[h] < b[h]) - int(a[h] > b[h])
        hist.append(up)
        if abs(up) > 17 - h:
            return h + 1, up, hist
    return 18, up, hist


def example():
    for seed in range(1, 200000):
        rng = np.random.default_rng(seed)
        a = ps.gen(rng, 90, 1)[0]; b = ps.gen(rng, 100, 1)[0]
        # B(100級)が18ホールまでもつれて勝ち、合計はAの方が少ない
        end, up, hist = match(a, b)
        if end == 18 and up == -1 and a.sum() <= b.sum() - 3 and a.sum() < 100:
            # 引き分けが2〜5ホール、ドーミーが出る
            if 2 <= int((a == b).sum()) <= 5 and max(abs(x) for x in hist) >= 2:
                return seed, a, b, hist
    return None, None, None, None


def mc(trials=100000, seed=20261130):
    rng = np.random.default_rng(seed)
    out = {}
    for la, lb in ((90, 90), (90, 100), (80, 110)):
        A = ps.gen(rng, la, trials); B = ps.gen(rng, lb, trials)
        flip = 0; ties_m = 0; ties_s = 0; early = 0; ends = []
        for t in range(trials):
            end, up, _ = match(A[t], B[t])
            sa, sb = A[t].sum(), B[t].sum()
            ms = np.sign(up)               # +:A勝ち
            ss = np.sign(sb - sa)          # +:A勝ち(少ない)
            if ms != 0 and ss != 0 and ms != ss: flip += 1
            ties_m += ms == 0; ties_s += ss == 0
            early += end < 18; ends.append(end)
        out[(la, lb)] = dict(flip=flip / trials, match_halved=ties_m / trials, stroke_tie=ties_s / trials,
                             early=early / trials, mean_end=float(np.mean(ends)))
    return out


if __name__ == "__main__":
    seed, a, b, hist = example()
    print("seed", seed)
    print("par", " ".join(map(str, PARS)))
    print("A  ", " ".join(map(str, a)), "計", a.sum(), "前半", a[:9].sum(), "後半", a[9:].sum())
    print("B  ", " ".join(map(str, b)), "計", b.sum(), "前半", b[:9].sum(), "後半", b[9:].sum())
    print("経過(Aのアップ)", hist)
    wa = int((a < b).sum()); wb = int((a > b).sum()); dr = int((a == b).sum())
    print("Aの勝ち", wa, "Bの勝ち", wb, "引き分け", dr)
    print("ホールマッチ(10pt) A視点", (wa - wb) * 10)
    print("ストローク勝負(1打10pt) A視点", (b.sum() - a.sum()) * 10)
    f = lambda x, y: int(np.sign(y - x))
    segs = (f(a[:9].sum(), b[:9].sum()), f(a[9:].sum(), b[9:].sum()), f(a.sum(), b.sum()))
    print("ナッソー(合計打数・各10) A視点 前/後/計", [s * 10 for s in segs], "合計", sum(segs) * 10)
    for k, v in mc().items():
        print(k, {kk: round(vv, 3) for kk, vv in v.items()})
