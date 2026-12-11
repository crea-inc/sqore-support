#!/usr/bin/env python3
"""rules/compe-tie.html の数値を出すシミュレーション(同ネットの順位の決め方・ブービー賞)。

新ペリアの計算は SQORE アプリ(Services/NewPeria.swift)と同じ式:
  隠しホール12(前半9から6・後半9から6)・1ホールはダブルパーで頭打ち・
  ハンデ = (隠し合計×1.5 − パー合計)×0.8(上限なし)・ネット = グロス − ハンデ。
  ネットは0.1刻みなので整数(×10)で比べる(アプリと同じ)。

1ホールの打数の作り方は tools/handicap_sim.py と同じ(HOLE_SD・FORM_SD・PAR_WEIGHT・mu_for)。
参加者の実力(平均グロス)は 平均97・標準偏差11 の正規分布(72〜130で切る)。
rules/new-peria.html の「参加者のレベル別の比較」と同じ置き方。

同ネットの決め方の比べ方:
  A「グロスの良い人が上」(幹事向けの案内でよく見る決め方)= 同ネットならハンデの少ない人が上と同じ
  B R&A Committee Procedures 5A(6) のカード照合:
     後半9ホールのグロス − ハンデ/2 → 最後の6ホール − ハンデ/3 → 最後の3ホール − ハンデ/6
     → 18番 − ハンデ/18。端数は丸めずに比べる。それでも並べば「決まらない」と数える。
     簡略化: R&A は18番の割合を書いていない(1/18 はこちらで置いた)。R&A では18番の後に
     前半の最後の6・3・1ホールへ進み、それでも並べば同順位かくじ引き。ここでは18番で止めている
     (18番まででほぼ全部決まるので、結果は変わらない)。
ネットの差の性質: ネット×10 = 10×グロス − 12×隠し合計 + 576 なので、同ネットになるのは
  5×(グロスの差) = 6×(隠し合計の差) のとき。グロスの差は必ず6の倍数(0・6・12…)。

使い方: python3 tools/compe_tie_sim.py
必要: Python 3.9+ と numpy
"""
from __future__ import annotations

import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from handicap_sim import FORM_SD, HOLE_SD, PAR_WEIGHT, PARS, mu_for  # noqa: E402

SEED = 20261211
TRIALS = 20000
SIZES = (12, 16, 20, 40)
MEAN, SD, LO, HI = 97.0, 11.0, 72.0, 130.0

# mu_for は重いので 0.5打刻みの表から引く
GRID = np.arange(LO, HI + 0.01, 0.5)
MU = np.array([mu_for(g) for g in GRID])


def compe(rng: np.random.Generator, n: int):
    skill = np.clip(rng.normal(MEAN, SD, n), LO, HI)
    mu = np.interp(skill, GRID, MU)
    x = (mu[:, None] * PAR_WEIGHT[None, :] + HOLE_SD * rng.standard_normal((n, 18))
         + FORM_SD * rng.standard_normal(n)[:, None] / 18)
    holes = PARS[None, :] + np.maximum(-1, np.rint(x)).astype(int)
    hidden = np.sort(np.concatenate([rng.choice(9, 6, replace=False),
                                     9 + rng.choice(9, 6, replace=False)]))
    hsum = np.minimum(holes[:, hidden], 2 * PARS[hidden][None, :]).sum(1)
    hcp10 = 12 * hsum - 8 * PARS.sum()           # アプリと同じ: ハンデ×10
    gross = holes.sum(1)
    net10 = 10 * gross - hcp10
    return holes, gross, hcp10, net10


def countback(holes, hcp10, idx):
    """R&A 5A(6)。idx の人たちの中で一番上の人を返す(決まらなければ None)。"""
    cand = list(idx)
    for sl, frac in ((slice(9, 18), 2), (slice(12, 18), 3), (slice(15, 18), 6), (slice(17, 18), 18)):
        v = {i: holes[i, sl].sum() - hcp10[i] / 10 / frac for i in cand}
        best = min(v.values())
        cand = [i for i in cand if abs(v[i] - best) < 1e-9]
        if len(cand) == 1:
            return cand[0]
    return None


def main():
    rng = np.random.default_rng(SEED)
    print(f"参加者の実力: 平均{MEAN:.0f}・標準偏差{SD:.0f}(72〜130)/各{TRIALS:,}回")
    for n in SIZES:
        c = dict(win=0, top3=0, booby=0, any=0, win_diff=0, win_cb_none=0, win_cb_higher=0,
                 booby_gross_rank=[], booby_bottom3=0, worst_gets_booby=0, worst_gets_last=0,
                 win_tied_n=[], win_gd={}, win_same_cb_none=0, win_same=0, win6=0, win6_hi=0, win6_none=0)
        for _ in range(TRIALS):
            holes, gross, hcp10, net10 = compe(rng, n)
            order = np.lexsort((hcp10, net10))      # アプリの表示順: ネット→ハンデの少ない方
            nets = net10[order]
            # 1位の同ネット
            tied1 = np.flatnonzero(net10 == nets[0])
            if len(tied1) > 1:
                c['win'] += 1
                c['win_tied_n'].append(len(tied1))
                a = order[0]                           # A: グロス(=ハンデ)の少ない人
                b = countback(holes, hcp10, tied1)
                gd = int(gross[tied1].max() - gross[tied1].min())
                c['win_gd'][gd] = c['win_gd'].get(gd, 0) + 1
                if len(tied1) == 2:
                    i, j = tied1
                    if gross[i] == gross[j]:
                        c['win_same'] += 1                 # グロス順では決まらない
                        if b is None:
                            c['win_same_cb_none'] += 1
                    else:
                        c['win6'] += 1
                        if b is None:
                            c['win6_none'] += 1
                        elif hcp10[b] > hcp10[a]:
                            c['win6_hi'] += 1
                if b is None:
                    c['win_cb_none'] += 1
                elif b != a:
                    c['win_diff'] += 1
                    if hcp10[b] > hcp10[a]:
                        c['win_cb_higher'] += 1
            # 3位までの賞に同ネットが絡む(3位と4位の境目を含む)
            if len(set(nets[:4])) < 4:
                c['top3'] += 1
            # ブービー(下から2番目)に同ネットが絡む
            if nets[-2] == nets[-3] or nets[-2] == nets[-1]:
                c['booby'] += 1
            if len(set(nets)) < n:
                c['any'] += 1
            # ブービーの人はグロスで下から何番目か
            wg = int((gross < gross[order[0]]).sum()) + 1   # 優勝者のグロス順位(同グロスは良い方)
            c.setdefault('wg', []).append(wg)
            booby = order[-2]
            grank = int((gross > gross[booby]).sum()) + 1   # 下から数えた順位(同グロスは良い方)
            c['booby_gross_rank'].append(grank)
            if grank <= 3:
                c['booby_bottom3'] += 1
            worst = np.flatnonzero(gross == gross.max())
            if booby in worst:
                c['worst_gets_booby'] += 1
            if order[-1] in worst:
                c['worst_gets_last'] += 1
        T = TRIALS
        print(f"\n== {n}人のコンペ")
        print(f"  優勝が同ネット      {100*c['win']/T:5.1f}%  (並んだ人数の平均 {np.mean(c['win_tied_n']) if c['win_tied_n'] else 0:.2f})")
        print(f"  3位までに同ネット    {100*c['top3']/T:5.1f}%")
        print(f"  ブービーに同ネット    {100*c['booby']/T:5.1f}%")
        print(f"  どこかに同ネット     {100*c['any']/T:5.1f}%")
        if c['win']:
            w = c['win']
            print(f"  優勝の同ネットで、R&Aのカード照合でも決まらない {100*c['win_cb_none']/w:.1f}%")
            print(f"  優勝の同ネットの、並んだ人のグロス差: {dict(sorted(c['win_gd'].items()))}")
            print(f"  2人で並んだとき: グロスも同じ {c['win_same']}回(照合でも決まらない {c['win_same_cb_none']})"
                  f"/グロス差あり {c['win6']}回 → 照合でハンデの多い人(グロスの悪い人)が勝つ {100*c['win6_hi']/max(1,c['win6']):.1f}%"
                  f"・決まらない {c['win6_none']}")
        wg = np.array(c['wg'])
        print(f"  (突き合わせ)優勝者のグロス: 1位 {100*(wg==1).mean():.1f}%・3位以内 {100*(wg<=3).mean():.1f}%")
        r = np.array(c['booby_gross_rank'])
        print(f"  ブービーの人のグロス: 下から1〜3番目 {100*c['booby_bottom3']/T:5.1f}%・平均で下から{r.mean():.1f}番目・"
              f"上半分 {100*(r > n/2).mean():.1f}%")
        print(f"  グロス最下位の人がブービー {100*c['worst_gets_booby']/T:5.1f}%・最下位(ブービーメーカー) {100*c['worst_gets_last']/T:5.1f}%")


if __name__ == "__main__":
    main()
