#!/usr/bin/env python3
"""握りで「スコアは悪くないのに負ける」理由を数字で確かめる計算(記事 column/nigiri-lose 用)。

ラスベガスは SQORE の NigiriEngine.vegasSPPoints と同じ式(新しいラウンドの既定):
  1の位フラット5pt / バーディで相手反転(SPの低い側の数字を反転・2段目から×2)/
  ダブルパーで自チーム反転 / ダブルパー打ち切り / 両チームのバーディは相殺 /
  キャリーは倍率で+1ずつ(上限なし)/ 組は打つ順の1・4番手と2・3番手(オナー順)。
  ニアピン・リーチは打数から決まらないので入れない。
オリンピックは金40・銀30・銅20・鉄10・ダイヤ50、精算は 自分の点×人数−全員の合計。

乱数の種は固定。`python3 tools/nigiri_lose_sim.py` で表の数字がそのまま出る。
"""
import math
import random
import statistics as st

SEED = 20261211

# ---------------------------------------------------------------- ラスベガス

def score_points(numA, numB, onesA, onesB, mode, ones_pt=5):
    """vegasScorePoints。Aの素点(小さい数字が勝ち)。"""
    if mode == "standard":
        return numB - numA
    tA, tB = numA // 10, numB // 10
    tens = (tB - tA) * 10
    if tA < tB:
        bonus = ones_pt if onesA < onesB else 0
    elif tA > tB:
        bonus = -ones_pt if onesB < onesA else 0
    else:
        bonus = ones_pt if onesA < onesB else (-ones_pt if onesA > onesB else 0)
    return tens + bonus


def cut(s, par, how):
    if how == "doublePar":
        return min(s, par * 2)
    if how == "triple":
        return min(s, par + 3)
    return s


def vegas_hole(a, b, par, mode="onesFlatFive", cut_how="doublePar", carry=1, detail=False):
    """a, b: 各チーム2人の生の打数。Aチームの点を返す(アプリの既定ルール)。"""
    ca = [cut(s, par, cut_how) for s in a]
    cb = [cut(s, par, cut_how) for s in b]
    aLo, aHi = min(ca), max(ca)
    bLo, bHi = min(cb), max(cb)
    pos = mode != "standard"
    one = (lambda s: min(s, 9)) if pos else (lambda s: s)
    aUnder = sum(max(0, par - s) for s in a)
    bUnder = sum(max(0, par - s) for s in b)
    aDp = sum(1 for s in a if s >= par * 2)
    bDp = sum(1 for s in b if s >= par * 2)
    spA, spB = aUnder - aDp, bUnder - bDp           # 同じチームのバーディとダブルパーは相殺
    baseA, baseB = aLo * 10 + one(aHi), bLo * 10 + one(bHi)
    flipA, flipB = aHi * 10 + one(aLo), bHi * 10 + one(bLo)
    n = abs(spA - spB)
    aF = n >= 1 and spA < spB
    bF = n >= 1 and spB < spA
    mult = 2 ** (n - 1) if n >= 1 else 1             # birdiePow(n-1)、×2の掛け重ね
    pts = score_points(flipA if aF else baseA, flipB if bF else baseB,
                       aLo if aF else aHi, bLo if bF else bHi, mode) * mult
    final = pts * carry
    if not detail:
        return final
    raw = score_points(baseA, baseB, aHi, bHi, mode)
    tens = (baseB // 10 - baseA // 10) * 10
    return dict(final=final, tens=tens, ones=raw - tens, flip=pts - raw,
                carry=final - pts, tie=(pts == 0))


def check_against_app_tests():
    """SQORE の Tests/NigiriEngineTests.swift の答えと照らす。"""
    cases = [  # (打数 p0..p3, par, mode, cut, Aの点)  A=p0,p3 / B=p1,p2
        ([4, 5, 5, 4], 4, "standard", "none", 11),       # testVegasStandard
        ([4, 5, 5, 4], 4, "onesFlatFive", "none", 15),   # testVegasOnesFlatFive
        ([4, 5, 5, 6], 4, "onesFlatFive", "none", 10),   # _tensWinButOnesLose
        ([3, 5, 6, 4], 4, "standard", "none", 31),       # testVegasBirdieFlip
        ([3, 4, 8, 4], 4, "standard", "triple", 80),     # testVegasTripleCutOnBirdieFlip
        ([3, 4, 8, 4], 4, "standard", "none", 100),      # testVegasSPBirdieVsDoublePar
        ([2, 5, 6, 4], 4, "standard", "none", 82),       # testVegasEagleFlipDoubles
        ([8, 4, 5, 4], 4, "standard", "none", -39),      # testVegasOwnDoubleParFlip
        ([3, 5, 6, 8], 4, "standard", "none", 18),       # testVegasMixedSameTeam…(相殺)
    ]
    for s, par, mode, c, want in cases:
        got = vegas_hole([s[0], s[3]], [s[1], s[2]], par, mode, c)
        assert got == want, (s, mode, c, got, want)
    return len(cases)


PARS = [4, 4, 3, 5, 4, 4, 3, 4, 5, 4, 3, 4, 5, 4, 4, 3, 4, 5]   # パー72

# パーからの打数の差の分け方(どのパーも同じ形)。平均はどちらも約 +1.2 打/ホール=約93。
TYPES = {
    "安定": {0: .15, 1: .55, 2: .27, 3: .03},
    "波あり": {-1: .07, 0: .31, 1: .26, 2: .16, 3: .12, 4: .08},
}


def mean_diff(dist):
    return sum(d * p for d, p in dist.items())


def draw(rng, dist, par):
    r, acc = rng.random(), 0.0
    for d, p in dist.items():
        acc += p
        if r < acc:
            return max(1, par + d)
    return max(1, par + max(dist))


def play_vegas(rng, dists):
    """4人の18ホール。各人の合計点・合計打数・内訳を返す。"""
    order = list(range(4))
    rng.shuffle(order)                               # 1番ホールの打つ順は席順
    tot = [0] * 4
    strokes = [0] * 4
    parts = [dict(tens=0, ones=0, flip=0, carry=0) for _ in range(4)]
    dps = [0] * 4
    lo = [0] * 4
    carry = 1
    for par in PARS:
        s = [draw(rng, d, par) for d in dists]
        A = [order[0], order[3]]
        B = [order[1], order[2]]
        r = vegas_hole([s[i] for i in A], [s[i] for i in B], par, carry=carry, detail=True)
        for i in range(4):
            sign = 1 if i in A else -1
            tot[i] += sign * r["final"]
            for k in parts[i]:
                parts[i][k] += sign * r[k]
            strokes[i] += s[i]
            dps[i] += s[i] >= par * 2
            mate = (A if i in A else B)
            other = mate[0] if mate[1] == i else mate[1]
            lo[i] += s[i] < s[other]
        carry = carry + 1 if r["tie"] else 1
        # 次の打つ順: このホールの打数の少ない順。同じ打数は前の順のまま
        order = sorted(order, key=lambda i: (s[i], order.index(i)))
    return tot, strokes, parts, dps, lo


def vegas_report(rounds=100_000):
    rng = random.Random(SEED)
    S, V = TYPES["安定"], TYPES["波あり"]
    print(f"ラスベガス(答え合わせ {check_against_app_tests()} 件 一致)")
    print(f"  1ホール平均(パーとの差): 安定 {mean_diff(S):+.3f} / 波あり {mean_diff(V):+.3f}")
    fields = [
        ("4人とも同じ腕前: 安定2人+波あり2人", [S, S, V, V]),
        ("ほかの3人が自分より5打うまい", None),
        ("ほかの3人が自分より5打下手", None),
    ]
    for name, dists in fields:
        print(f"\n[{name}]")
        rows = []
        if dists is not None:
            res = [play_vegas(rng, dists) for _ in range(rounds)]
            for label, idx in (("安定", [0, 1]), ("波あり", [2, 3])):
                rows.append((label, res, idx))
        else:
            k = -0.28 if "うまい" in name else 0.28   # 18ホールで約5打
            # ほかの3人は 安定2人・波あり1人
            others = [S, V, S]
            for label, me in (("安定", S), ("波あり", V)):
                ds = [me] + [blend_shift(o, k) for o in others]
                res = [play_vegas(rng, ds) for _ in range(rounds)]
                rows.append((label, res, [0]))
        for label, res, idx in rows:
            pts = [r[0][i] for r in res for i in idx]
            stk = [r[1][i] for r in res for i in idx]
            lose = sum(1 for p in pts if p < 0) / len(pts)
            part = {k: st.mean(r[2][i][k] for r in res for i in idx) for k in res[0][2][0]}
            dp = st.mean(r[3][i] for r in res for i in idx)
            lo = st.mean(r[4][i] for r in res for i in idx) / len(PARS)
            print(f"  {label}: 打数平均 {st.mean(stk):.1f}  点の平均 {st.mean(pts):+.1f}  "
                  f"負けで終わる {lose:.0%}  ダブルパー {dp:.2f}回  相方より少ない打数(10の位になる) {lo:.0%}  "
                  f"内訳 10の位 {part['tens']:+.1f} / 1の位5pt {part['ones']:+.1f} / "
                  f"反転・倍 {part['flip']:+.1f} / キャリー {part['carry']:+.1f}")


def blend_shift(dist, k):
    """平均を k 打だけ動かす: 各段の確率の一部を隣の段へ移す。"""
    out = dict(dist)
    step = 1 if k > 0 else -1
    moved = abs(k)
    new = {}
    for d, p in out.items():
        new[d] = new.get(d, 0) + p * (1 - moved)
        new[d + step] = new.get(d + step, 0) + p * moved
    return new


# ---------------------------------------------------------------- オリンピック

# 1パットで入る割合(メートル)。Shot Scope のハンデ別の値(MyGolfSpy「Shot Scope Case Study」:
# 6フィート(1.8m)以内 スクラッチ87%・25ハンデ73% / 6〜18フィート(1.8〜5.5m) 31%・11% /
# 18フィートより遠い スクラッチ4%・15ハンデより上1%)の間に入るよう、平均90前後の人として置いた形。
MAKE = [(0.5, .95), (1, .80), (1.5, .62), (2, .45), (3, .25), (4, .15),
        (5.5, .08), (7, .04), (10, .02), (15, .01), (20, .006), (40, .003)]


def make_p(d):
    if d <= MAKE[0][0]:
        return MAKE[0][1]
    for (d0, p0), (d1, p1) in zip(MAKE, MAKE[1:]):
        if d <= d1:
            t = (d - d0) / (d1 - d0)
            return math.exp(math.log(p0) + t * (math.log(p1) - math.log(p0)))
    return MAKE[-1][1]


MEDAL = [40, 30, 20, 10]   # 遠い順に 金・銀・銅・鉄
DIAMOND = 50

# 2打目(パー3は1打目)の行き先: (グリーンに乗る率, 乗った時の距離の真ん中m, 外した時の寄せの距離の真ん中m)
OLY_TYPES = {
    "ふつう":          dict(on=.35, on_med=8.0, chip_med=3.0, chipin=.02),
    "遠くに乗せがち":   dict(on=.45, on_med=13.0, chip_med=3.0, chipin=.02),
    "ぎりぎり外しがち": dict(on=.15, on_med=8.0, chip_med=3.0, chipin=.02),
}


def oly_hole(rng, types):
    pos = []            # (距離, 人)
    pts = [0] * 4
    for i, t in enumerate(types):
        if rng.random() < t["on"]:
            pos.append((rng.lognormvariate(math.log(t["on_med"]), .5), i))
        elif rng.random() < t["chipin"]:
            pts[i] = DIAMOND
        else:
            pos.append((rng.lognormvariate(math.log(t["chip_med"]), .6), i))
    pos.sort(reverse=True)                            # 遠い順
    for rank, (d, i) in enumerate(pos):
        if rng.random() < make_p(d):
            pts[i] = MEDAL[rank]
    return pts, {i: (rank, d) for rank, (d, i) in enumerate(pos)}


def oly_report(rounds=100_000):
    rng = random.Random(SEED + 1)
    print("\nオリンピック(1点=アプリの既定の点。精算=自分×4−全員の合計)")
    print("  メダルごとの『点×入る率』(その距離から):")
    for name, v, d in (("金 15m", 40, 15), ("金 10m", 40, 10), ("銀 6m", 30, 6),
                       ("銅 3m", 20, 3), ("鉄 1.5m", 10, 1.5), ("鉄 1m", 10, 1)):
        print(f"    {name}: {v} × {make_p(d):.0%} = {v * make_p(d):.1f}")
    base = OLY_TYPES["ふつう"]
    for name, t in OLY_TYPES.items():
        types = [t, base, base, base]
        settle, rank_cnt = [], [0] * 5
        for _ in range(rounds):
            tot = [0] * 4
            for _h in range(18):
                p, ranks = oly_hole(rng, types)
                for i in range(4):
                    tot[i] += p[i]
                rank_cnt[ranks[0][0] if 0 in ranks else 4] += 1
            settle.append(tot[0] * 4 - sum(tot))
        n = rounds * 18
        print(f"  {name}(ほか3人はふつう): 精算の平均 {st.mean(settle):+.0f}  "
              f"負けで終わる {sum(1 for x in settle if x < 0) / rounds:.0%}  "
              f"金の位置 {rank_cnt[0] / n:.0%} / 鉄の位置 {rank_cnt[3] / n:.0%}")


def oly_chip_report(rounds=50_000):
    rng = random.Random(SEED + 2)
    base = OLY_TYPES["ふつう"]
    print("  ぎりぎり外しがちな人の寄せの距離で、どう変わるか(ほかの3人の寄せは3m):")
    for cm in (2, 3, 4, 5, 6):
        t = dict(OLY_TYPES["ぎりぎり外しがち"], chip_med=cm)
        settle = []
        for _ in range(rounds):
            tot = [0] * 4
            for _h in range(18):
                p, _r = oly_hole(rng, [t, base, base, base])
                tot = [x + y for x, y in zip(tot, p)]
            settle.append(tot[0] * 4 - sum(tot))
        print(f"    寄せ {cm}m: 精算の平均 {st.mean(settle):+.0f}  負けで終わる {sum(1 for x in settle if x < 0) / rounds:.0%}")


if __name__ == "__main__":
    vegas_report()
    oly_report()
    oly_chip_report()
