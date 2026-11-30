#!/usr/bin/env python3
"""rules/skins.html の数値を出す検算。

ホールベストの計算はSQOREアプリ(NigiriEngine.holeBestClassify / holeBestCarryInto / holeBestPool / holeBestHole)と同じ:
  - そのホールの最少打数が1人だけ → 勝者。同点(キャリー条件=トップ2人同スコア) → 勝者なしで持ち越し+1
  - 勝者のホールの倍率 = min(1 + 持ち越し, 上限)。勝ったら 持ち越し = max(0, 1 + 持ち越し − 上限)
  - 上限なし = 倍率は 1 + 持ち越し、勝ったら持ち越しは0
  - 最後のホールを過ぎて残った持ち越しは消える
  - 勝者は他の全員から ポイント×倍率 ずつ受け取る(人数×自分の点 − 全員の点の合計)
打数の出し方は tools/point_sim.py と同じ分布。バーディ等の加点・ニアピンは付けない素の状態。
使い方: python3 tools/skins_sim.py
"""
import sys, pathlib
import numpy as np
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import point_sim as ps

PARS = ps.PARS


def play(S, cap, pt=10):
    """S: (n,18)。cap=None で上限なし。戻り値: (各ホールの勝者, 倍率, 各自の合計pt, 最後に消えた持ち越し)"""
    n = S.shape[0]
    carry = 0
    winners, pools = [], []
    got = np.zeros(n, dtype=int)
    for h in range(18):
        m = S[:, h].min()
        w = np.where(S[:, h] == m)[0]
        if len(w) == 1:
            pool = 1 + carry if cap is None else min(1 + carry, cap)
            carry = 0 if cap is None else max(0, 1 + carry - cap)
            winners.append(int(w[0])); pools.append(pool)
            got[w[0]] += pt * pool
        else:
            carry += 1
            winners.append(None); pools.append(0)
    net = n * got - got.sum()
    return winners, pools, net, got, carry


def find_example():
    levels = [80, 90, 100, 110]
    for seed in range(1, 20000):
        rng = np.random.default_rng(seed)
        S = np.stack([ps.gen(rng, g, 1)[0] for g in levels])
        w, p, net, got, lost = play(S, None)
        _, _, _, _, lost3 = play(S, 3)
        # 持ち越しが4ホール以上続き、最終ホールで同点
        run = best = 0
        for x in w:
            run = run + 1 if x is None else 0
            best = max(best, run)
        if best >= 4 and w[17] is None:
            return seed, S
    return None, None


def mc(levels, trials=100000, seed=20261130):
    rng = np.random.default_rng(seed)
    S = np.stack([ps.gen(rng, g, trials) for g in levels], axis=1)  # (T,n,18)
    n = len(levels)
    res = {"last_tie": 0, "lost_unl": 0, "lost_cap3": 0, "decided": 0.0, "win_unl": np.zeros(n), "win_cap": np.zeros(n)}
    cnt = 0
    for t in range(trials):
        w, p, net, got, lost = play(S[t], None)
        w3, p3, net3, got3, lost3 = play(S[t], 3)
        res["last_tie"] += w[17] is None
        res["lost_unl"] += lost > 0
        res["lost_cap3"] += lost3 > 0
        res["decided"] += sum(x is not None for x in w)
        res["win_unl"] += got / 10
        res["win_cap"] += got3 / 10
    for k in ("last_tie", "lost_unl", "lost_cap3", "decided"):
        res[k] /= trials
    res["win_unl"] /= trials; res["win_cap"] /= trials
    return res


if __name__ == "__main__":
    seed, S = find_example()
    print("example seed", seed)
    names = "ABCD"
    for r in range(4):
        print(names[r], " ".join(f"{x}" for x in S[r]), "計", S[r].sum())
    print("par", " ".join(map(str, PARS)))
    for label, cap in (("上限なし(スキンズ)", None), ("上限3(アプリ既定)", 3)):
        w, p, net, got, lost = play(S, cap)
        print(label)
        print(" 勝者", " ".join("-" if x is None else names[x] for x in w))
        print(" 倍率", " ".join(map(str, p)))
        print(" 獲得(スキン換算pt)", dict(zip(names, got)), "精算", dict(zip(names, net.tolist())), "消えた持ち越し", lost)
    # キャリーなし
    n = 4; got = np.zeros(4, dtype=int)
    for h in range(18):
        m = S[:, h].min(); w = np.where(S[:, h] == m)[0]
        if len(w) == 1: got[w[0]] += 10
    print("キャリーなし 獲得", got, "精算", (4 * got - got.sum()).tolist())
    for lv in ([90, 90, 90, 90], [80, 90, 100, 110]):
        r = mc(lv)
        print(lv, {k: (np.round(v, 2).tolist() if hasattr(v, "tolist") else round(v, 3)) for k, v in r.items()})
