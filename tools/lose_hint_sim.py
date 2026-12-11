#!/usr/bin/env python3
"""アプリの「負けた理由の一言」を出す条件を決めるための計算。

nigiri_lose_sim.py と同じ式・同じ腕前の分け方で、負けたラウンドのうち
それぞれの一言が何割で出るかを数える(当たり前にならないよう、負けの1〜2割を目安にする)。

A 組み合わせ(ラスベガス・打つ順で組む既定): ホールごとに3通りの組で計算した自分の点の平均と、
  実際の点の差を足す。キャリーの倍率は実際の値のまま(ほかのホールは動かさない)。
B キャリー中の大たたき(ラスベガス): 倍率が2以上のホールで、自分がパー+3以上かダブルパー。
  そのホールの自分の打数をボギーにして計算し直した差。一番大きい1ホールだけ。
C メダルの数は一番多いのに負け(オリンピック)。

`python3 tools/lose_hint_sim.py`
"""
import random
import statistics as st

from nigiri_lose_sim import (PARS, TYPES, SEED, vegas_hole, draw, blend_shift,
                             oly_hole, OLY_TYPES, check_against_app_tests)

PAIRINGS = [((0, 3), (1, 2)), ((0, 1), (2, 3)), ((0, 2), (1, 3))]   # 4人の組み方は3通り


def pts_for(i, A, B, s, par, carry):
    r = vegas_hole([s[j] for j in A], [s[j] for j in B], par, carry=carry)
    return r if i in A else -r


def play(rng, dists):
    order = list(range(4))
    rng.shuffle(order)
    tot = [0] * 4
    avg = [0.0] * 4          # 3通りの組の平均の合計
    strokes = [0] * 4
    big = [0] * 4            # 一番大きい「ボギーなら」の差(負の値=失った)
    carry = 1
    for par in PARS:
        s = [draw(rng, d, par) for d in dists]
        A = [order[0], order[3]]
        B = [order[1], order[2]]
        r = vegas_hole([s[j] for j in A], [s[j] for j in B], par, carry=carry, detail=True)
        for i in range(4):
            mine = r["final"] if i in A else -r["final"]
            tot[i] += mine
            strokes[i] += s[i]
            avg[i] += sum(pts_for(i, pa, pb, s, par, carry) for pa, pb in PAIRINGS) / 3
            if carry >= 2 and (s[i] >= par + 3 or s[i] >= par * 2):
                s2 = list(s)
                s2[i] = par + 1
                d = mine - pts_for(i, A, B, s2, par, carry)
                big[i] = min(big[i], d)
        carry = carry + 1 if r["tie"] else 1
        order = sorted(order, key=lambda i: (s[i], order.index(i)))
    return tot, avg, strokes, big


def vegas(rounds=100_000):
    rng = random.Random(SEED + 10)
    S, V = TYPES["安定"], TYPES["波あり"]
    fields = {
        "同じ腕前": [S, S, V, V],
        "自分が5打下手": [S] + [blend_shift(o, -0.28) for o in (S, V, S)],
        "自分が5打うまい": [S] + [blend_shift(o, 0.28) for o in (S, V, S)],
        "自分が波あり・同じ腕前": [V, S, S, V],
    }
    print(f"ラスベガス(答え合わせ {check_against_app_tests()} 件 一致)")
    for name, dists in fields.items():
        res = [play(rng, dists) for _ in range(rounds)]
        lost = [(t[0], a[0], sk, b[0]) for t, a, sk, b in res if t[0] < 0]
        # 打数の条件: 自分の合計が4人の平均以下
        okstk = lambda r: r[2][0] <= sum(r[2]) / 4
        lost_ok = [(t[0], a[0], b[0]) for t, a, sk, b in res if t[0] < 0 and sk[0] <= sum(sk) / 4]
        print(f"\n[{name}] 負け {len(lost) / rounds:.0%}  負けの平均 {st.mean(x[0] for x in lost):+.0f}pt"
              f"  そのうち打数が4人の平均以下 {len(lost_ok) / max(1, len(lost)):.0%}")
        for T in (10, 20, 30, 40):
            # A: 組の差(実際−平均)が −T 以下・負けの半分以上・打数が平均以下
            a_fire = sum(1 for t, a, b in lost_ok if t - a <= -T and (t - a) <= t / 2)
            a_any = sum(1 for t, a, sk, b in lost if t - a <= -T and (t - a) <= t / 2)
            b_fire = sum(1 for t, a, sk, b in lost if b <= -T)
            print(f"  {T:>2}pt: A(打数条件あり) {a_fire / len(lost):5.1%}  A(なし) {a_any / len(lost):5.1%}"
                  f"  B {b_fire / len(lost):5.1%}")


def olympic(rounds=100_000):
    rng = random.Random(SEED + 11)
    base = OLY_TYPES["ふつう"]
    print("\nオリンピック")
    for name, t in OLY_TYPES.items():
        types = [t, base, base, base]
        lost = most = most_strict = 0
        for _ in range(rounds):
            tot = [0] * 4
            cnt = [0] * 4
            for _h in range(18):
                p, _r = oly_hole(rng, types)
                for i in range(4):
                    tot[i] += p[i]
                    cnt[i] += p[i] > 0
            settle = tot[0] * 4 - sum(tot)
            if settle < 0:
                lost += 1
                others = max(cnt[1:])
                most += cnt[0] >= others and cnt[0] >= 3
                most_strict += cnt[0] > others and cnt[0] >= 3
        print(f"  {name}: 負け {lost / rounds:.0%}  メダル数が一番多い(同数含む・3個以上) {most / lost:.1%}"
              f"  単独で一番 {most_strict / lost:.1%}")


if __name__ == "__main__" and "leadoff" not in __import__("sys").argv:
    vegas()
    olympic()


def leadoff(rounds=100_000):
    """D 1番手のホール(1年分): 打つ順1・4番手が組む既定で、1番手(前のホールで一番少なかった人)の
    ホールとほかのホールの、1ホールあたりの点の平均。最初のホール(前のホールが無い)は数えない。
    2026-12-11 の結果(3万ラウンド): どの腕前でも1番手のほうが +0.2〜0.7pt 良い=不利ではないので、アプリには入れない。
    `python3 tools/lose_hint_sim.py leadoff`"""
    rng = random.Random(SEED + 30)
    S, V = TYPES["安定"], TYPES["波あり"]
    fields = {
        "同じ腕前": [S, S, V, V],
        "自分が5打うまい": [S] + [blend_shift(o, 0.28) for o in (S, V, S)],
        "自分が5打下手": [S] + [blend_shift(o, -0.28) for o in (S, V, S)],
        "自分が波あり・同じ腕前": [V, S, S, V],
    }
    print("\n1番手のホール(自分=0番の人)")
    for name, dists in fields.items():
        lead, other = [], []
        for _ in range(rounds):
            order = list(range(4))
            rng.shuffle(order)
            carry = 1
            for k, par in enumerate(PARS):
                s = [draw(rng, d, par) for d in dists]
                A = [order[0], order[3]]
                B = [order[1], order[2]]
                r = vegas_hole([s[j] for j in A], [s[j] for j in B], par, carry=carry, detail=True)
                mine = r["final"] if 0 in A else -r["final"]
                if k > 0:
                    (lead if order[0] == 0 else other).append(mine)
                carry = carry + 1 if r["tie"] else 1
                order = sorted(order, key=lambda i: (s[i], order.index(i)))
        print(f"  [{name}] 1番手 {st.mean(lead):+.2f}pt({len(lead) / rounds:.1f}H/R)"
              f"  ほか {st.mean(other):+.2f}pt  差 {st.mean(lead) - st.mean(other):+.2f}pt")


if __name__ == "__main__" and "leadoff" in __import__("sys").argv:
    leadoff(30_000)
