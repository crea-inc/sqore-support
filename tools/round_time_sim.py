#!/usr/bin/env python3
"""ゴルフのハーフの時間の試しの計算(course/round-time.html 用)。

型は Choi・Fu・Whitt (2017) "Using Simulation to Improve the Pace of Play" の段階の型。
各ホールを段階に分け、前の組が先の段階を終えるまで次の段階に進めない。追い越しは無し。

ハーフ9ホール: パー4・5・4・3・4・4・3・5・4(パー36)。
  パー3: ①ティー3.50(前の組が③を終えてから) ②移動2.00 ③グリーン2.67           → 1組ずつ
  パー4: ①ティーと移動4.00(前の組が②を終えてから) ②セカンド2.00(前が③を終えてから) ③グリーン4.00 → 2組
  パー5: ①4.00(前が②を終えてから) ②2打目2.00(前が④を終えてから) ③移動2.00
         ④3打目1.33(前が⑤を終えてから) ⑤グリーン4.00                         → 3組
  短いパー5: ②2打目が「前の組が⑤(グリーン)を終えてから」になる                  → 2組
各段階の時間は平均±1.5分(平均が1.5より小さければ±平均)の三角分布。
ロストボール: 各ホールの①で確率 p、+3分(規則18.2a の探す時間の上限)。
ホールをふさがない時間(ホール間の移動・茶店など)を、ホールの間で m 分(8回)。
m は「7分間隔・受付150分(22組)の平均のハーフが 142.5分(=4時間45分÷2)」になるように決める。

使い方: python3 tools/round_time_sim.py
"""
import numpy as np

SEED = 20261207
REPS = 10000
PARS = [4, 5, 4, 3, 4, 4, 3, 5, 4]
WINDOW = 150  # スタートの受付(分)

# (平均時間, 前の組のどの段階の終わりを待つか(None=待たない))
STAGES = {
    3: [(3.50, 2), (2.00, None), (2.67, None)],
    4: [(4.00, 1), (2.00, 2), (4.00, None)],
    5: [(4.00, 1), (2.00, 3), (2.00, None), (1.33, 4), (4.00, None)],
    55: [(4.00, 1), (2.00, 4), (2.00, None), (1.33, 4), (4.00, None)],  # 短いパー5
}


def tri(rng, mean, n):
    w = min(1.5, mean)
    return rng.triangular(mean - w, mean, mean + w, n)


def run(tau, k=1.0, m=0.0, p_lost=0.05, short5=None, slow_at=None, slow_mult=1.0,
        slow_lost=None, reps=REPS, seed=SEED, wait_frac=1.0):
    """返り値: (組ごとのハーフの平均(分), 組×ホールのティーの待ちの平均(分))
    short5: 短いパー5にするホール番号(0始まり)の集合。wait_frac: そのうち2打目で待つ組の割合。"""
    rng = np.random.default_rng(seed)
    n = -(-WINDOW // tau)  # 0分から150分未満にスタートする組の数
    short5 = short5 or set()
    prev_end = None  # 前の組の、ホールごと・段階ごとの終わりの時刻
    halves = np.zeros(n)
    waits = np.zeros((n, 9))
    for g in range(n):
        t = np.full(reps, float(g * tau))  # 1番ティーに着いた時刻
        start = t.copy()
        mult = slow_mult if g == slow_at else 1.0
        pl = slow_lost if (g == slow_at and slow_lost is not None) else p_lost
        ends = []
        for h, par in enumerate(PARS):
            if h > 0:
                t = t + m
            arrive = t.copy()
            if par == 5 and h in short5:
                st = STAGES[55]
                waiter = rng.random(reps) < wait_frac
            else:
                st = STAGES[par]
                waiter = None
            e = []
            for i, (mean, dep) in enumerate(st):
                if dep is not None and prev_end is not None:
                    d = prev_end[h][dep]
                    if waiter is not None and i == 1:  # 短いパー5の2打目: 待たない組は普通のパー5と同じ(③の終わりを待つ)
                        d = np.where(waiter, d, prev_end[h][3])
                    t = np.maximum(t, d)
                if i == 0:
                    waits[g, h] = (t - arrive).mean()
                dur = tri(rng, mean * k * mult, reps)
                if i == 0:
                    dur = dur + np.where(rng.random(reps) < pl, 3.0, 0.0)
                t = t + dur
                e.append(t.copy())
            ends.append(e)
        prev_end = ends
        halves[g] = (t - start).mean()
    return halves, waits


def calibrate(k=1.0, target=142.5, reps=3000):
    lo, hi = 0.0, 15.0
    for _ in range(18):
        mid = (lo + hi) / 2
        h, _ = run(7, k=k, m=mid, reps=reps)
        if h.mean() < target:
            lo = mid
        else:
            hi = mid
    return round((lo + hi) / 2, 2)


def hm(x):
    x = int(round(x))
    return '%d:%02d' % (x // 60, x % 60)


if __name__ == '__main__':
    M = calibrate()
    print('m =', M)
    print('\nA 間隔ごとのハーフ(スタート順)')
    res = {}
    for tau in (6, 7, 8, 10):
        h, w = run(tau, m=M)
        res[tau] = (h, w)
        n = len(h)
        tw = w.mean(axis=0)
        p3 = (tw[3] + tw[6]) / tw.sum()
        print(f'{tau}分 {n}組 1番目{hm(h[0])} 5番目{hm(h[4])} 10番目{hm(h[9])} 15番目{hm(h[min(14,n-1)])} 最後{hm(h[-1])} 平均{hm(h.mean())} 待ち合計(全組平均){tw.sum():.1f}分 うちパー3 {p3*100:.0f}%')
        print('   組ごと', ' '.join(f'{x:.1f}' for x in h))
        print('   ホール別の待ち', ' '.join(f'{x:.1f}' for x in tw))
    print('\nC 打数の多い組を5番目に1組(段階×1.095、ロスト15%)')
    for tau in (7, 8, 10):
        base = res[tau][0]
        for lab, mult, pl in (('基準', 1.095, 0.15), ('打つ時間8割', 1.126, 0.15), ('ロスト25%', 1.095, 0.25)):
            s, _ = run(tau, m=M, slow_at=4, slow_mult=mult, slow_lost=pl)
            d = s - base
            print(f'{tau}分 {lab}: その組+{d[4]:.1f} 直後+{d[5]:.1f} 5組後ろ+{d[9]:.1f} 10組後ろ+{d[14]:.1f} 最後+{d[-1]:.1f}')
    print('\nD 2番を短いパー5に')
    for tau in (7, 8):
        a, wa = res[tau]
        for frac in (1.0, 0.5):
            b, wb = run(tau, m=M, short5={1}, wait_frac=frac)
            print(f'{tau}分 待つ組{int(frac*100)}%: 平均{hm(a.mean())}→{hm(b.mean())} 最後{hm(a[-1])}→{hm(b[-1])} 2番ティーの待ち{wa[:,1].mean():.1f}→{wb[:,1].mean():.1f}分')
        b, wb = run(tau, m=M, short5={1})
        print('   ホール別の待ち(短いパー5)', ' '.join(f'{x:.1f}' for x in wb.mean(axis=0)))
    print('\nE ロストの確率')
    for tau in (7, 8):
        for p in (0.0, 0.05, 0.10, 0.20):
            a, _ = run(tau, m=M, p_lost=p)
            print(f'{tau}分 {int(p*100)}%: 平均{hm(a.mean())} 最後{hm(a[-1])}')
    print('\nF 感度(段階の倍率 k を変え、m を合わせ直して7分の平均を2:22に保つ)')
    for k in (0.9, 1.0, 1.1):
        mk = calibrate(k=k)
        out = []
        for tau in (7, 8, 10):
            h, _ = run(tau, k=k, m=mk, reps=5000)
            out.append(f'{tau}分 1番目{hm(h[0])} 最後{hm(h[-1])} 平均{hm(h.mean())}')
        print(f'k={k} m={mk}: ' + ' / '.join(out))
    print('\nG 受付150分に入る組と人数(アウト・イン4人ずつ)')
    for tau in (6, 7, 8, 10):
        n = -(-WINDOW // tau)  # 0分から150分未満にスタートする組の数
        print(f'{tau}分: 片側{n}組 合計{n*2*4}人')
