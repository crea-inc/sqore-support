#!/usr/bin/env python3
"""見出しと中央寄せの文が、スマホで言葉の途中で折れないようにする。

「本格 / 派」のように割れるのを防ぐため、文節の切れ目に <wbr> を入れる。
折り方の決まりは assets/footer.css の「文節で折る」。iPhone の Safari でも効く。
文節は手元の Chrome(word-break: auto-phrase)で出し、tools/jp_breaks.json に控える
(前に出した文は Chrome を開かない)。何度走らせても同じ結果になる。

使い方: python3 tools/jp_breaks.py          全ページ
        python3 tools/jp_breaks.py news/index.html ...
mknews.py と articles/build.py は書き出した後に自分で呼ぶ。
"""
import html
import json
import os
import re
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = os.path.join(ROOT, "tools", "jp_breaks.json")
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
# 中央に寄せている文のクラス。左寄せの長い本文には入れない
CENTER = {"lead", "sub", "ttl", "score-note", "games-note", "demo-cap", "demo-note", "oc-pnote", "better-more", "center"}
SKIP = re.compile(r"<(script|style|svg|template)\b.*?</\1>|<!--.*?-->", re.S)
TARGET = re.compile(r"<(h[1-4]|figcaption|p|td|th)\b([^>]*)>(.*?)</\1>", re.S)
CTA = re.compile(r'<div class="cta">.*?</div>', re.S)
TOKEN = re.compile(r"<[^>]*>|&[#\w]+;|.", re.S)
JP = re.compile(r"[\u3040-\u30ff\u4e00-\u9fff]")


def targets(src):
    """直す所の (始まり, 終わり) を返す。"""
    skip = [m.span() for m in SKIP.finditer(src)]
    cta = [m.span() for m in CTA.finditer(src)]
    cmp = [m.span() for m in re.finditer(r'<table[^>]*class="[^"]*\bcmp\b.*?</table>', src, re.S)]
    for m in TARGET.finditer(src):
        if any(a <= m.start() < b for a, b in skip):
            continue
        if m.group(1) in ("td", "th"):                      # 数字の表に入れると列が細くなり行が増える。機能の比較表だけ
            if not any(a <= m.start() < b for a, b in cmp):
                continue
        if m.group(1) == "p":
            c = re.search(r'class="([^"]*)"', m.group(2))
            if not (c and CENTER & set(c.group(1).split())) and not any(a <= m.start() < b for a, b in cta):
                continue
        yield m.span(3)


def plain(inner):
    return "".join(html.unescape(t) for t in TOKEN.findall(inner) if not t.startswith("<"))


LONG = 10  # 見出しの字で小さいスマホ(幅320)に1行で入る長さ


def tidy(parts, words):
    """Chrome の文節のおかしな所を直す。長すぎる文節は単語の切れ目でさらに分ける。"""
    t = "".join(parts)
    cuts, n = set(), 0
    for p in parts[:-1]:
        n += len(p)
        cuts.add(n)
    for m in re.finditer(r"と(?=し(?:て|た))", t):          # アプリと|しても → アプリ|としても
        if m.end() in cuts:
            cuts.discard(m.end())
            cuts.add(m.start())
    for m in re.finditer(r"[」）』](?:から|まで|など|[がをにはのでともへや])(?![ぁ-ん])", t):  # 」|が → 」が|
        if m.start() + 1 in cuts:
            cuts.discard(m.start() + 1)
            cuts.add(m.end())
    for m in re.finditer(r"(?:その|この|あの|どの)(?=[一-鿿])", t):  # その|日 → その日
        cuts.discard(m.end())
    cuts -= {0, len(t)}
    edge = [0, *sorted(cuts), len(t)]
    for a, b in zip(edge, edge[1:]):
        while b - a > LONG:                                 # 右の頭がひらがな・記号になる所では切らない
            ok = [w for w in words if a + 2 <= w <= b - 2 and re.match(r"[ァ-ヴ一-鿿]", t[w])
                  and not re.match(r"[（「『]", t[w - 1])]
            ok = [w for w in ok if w - a <= LONG] or ok[:1]
            if not ok and b - a > 12:                       # ひらがなだけの長い語(つながりにくく|なっています)
                ok = [w for w in words if a + 4 <= w <= min(b - 4, a + LONG) and re.match(r"[ぁ-ん]", t[w])]
            if not ok:
                break
            a = max(ok)
            cuts.add(a)
    edge = [0, *sorted(cuts), len(t)]
    return [t[a:b] for a, b in zip(edge, edge[1:])]


def phrases(texts):
    """文 → 文節の一覧。知らない文だけ Chrome に聞く。"""
    try:
        cache = json.load(open(CACHE, encoding="utf-8"))
    except FileNotFoundError:
        cache = {}
    new = sorted(set(texts) - set(cache))
    if new:
        # 幅0だと Chrome は文節をあきらめて1字ずつ折る。先頭に空の箱を置き、1行目に入る量を
        # 1字ずつ変えて「1行目がどこで終わるか」を集めると、文節の切れ目だけが残る
        page = """<!DOCTYPE html><html lang="ja"><meta charset="utf-8">
<style>div{font:16px "Hiragino Sans";word-break:auto-phrase;width:99999px}i{display:inline-block;width:1px;height:1px}</style><body><script>
const T=%s,out=T.map(t=>{const d=document.createElement('div');d.append(document.createElement('i'),t);document.body.append(d);
const n=d.lastChild,r=document.createRange(),at=i=>{r.setStart(n,i);r.setEnd(n,i+1);const b=r.getClientRects()[0];return b&&b.width?b:null};
const x0=d.getBoundingClientRect().left,ends=[],vis=[];
for(let i=0;i<t.length;i++){const b=at(i);if(b){vis.push(i);ends.push(b.right-x0)}}
const cut=new Set();
for(let k=0;k<vis.length-1;k++){d.style.width=(ends[k]+.5)+'px';const top=d.firstChild.getBoundingClientRect().bottom;
let lo=0,hi=vis.length;while(lo<hi){const m=(lo+hi)>>1,b=at(vis[m]);if(!b||b.top<top)lo=m+1;else hi=m}
if(lo>0&&lo<vis.length)cut.add(vis[lo])}
d.remove();const ls=[];let a=0;[...cut].sort((p,q)=>p-q).forEach(c=>{ls.push(t.slice(a,c));a=c});ls.push(t.slice(a));
return [ls,[...new Intl.Segmenter('ja',{granularity:'word'}).segment(t)].map(s=>s.index)]});
const p=document.createElement('pre');p.id='out';p.textContent=encodeURIComponent(JSON.stringify(out));document.body.append(p)
</script>""" % json.dumps(new, ensure_ascii=False).replace("</", "<\\/")
        with tempfile.TemporaryDirectory() as d:
            f = os.path.join(d, "p.html")
            open(f, "w", encoding="utf-8").write(page)
            dom = subprocess.run([CHROME, "--headless=new", "--user-data-dir=" + d + "/c", "--dump-dom", "file://" + f],
                                 capture_output=True, text=True, timeout=60).stdout
        from urllib.parse import unquote
        got = json.loads(unquote(re.search(r'<pre id="out">([^<]*)</pre>', dom).group(1)))
        for t, g in zip(new, got):
            assert "".join(g[0]) == t, t
            cache[t] = tidy(*g)
        json.dump(cache, open(CACHE, "w", encoding="utf-8"), ensure_ascii=False, indent=0, sort_keys=True)
    return cache


def insert(inner, parts):
    cuts, n = set(), 0
    for p in parts[:-1]:
        n += len(p)
        cuts.add(n)
    out, pos = [], 0
    for t in TOKEN.findall(inner):
        if not t.startswith("<"):
            if pos in cuts:
                out.append("<wbr>")
                cuts.discard(pos)
            # 閉じかっこの直後は <wbr> が無くても折れるので、次の1字とくっつける
            if re.match(r"[ぁ-ん]", t) and out and re.fullmatch(r"[」）』]", out[-1]):
                out[-1] = f'<span class="kg">{out[-1]}{t}</span>'
                pos += 1
                continue
            pos += len(html.unescape(t))
        out.append(t)
    return "".join(out)


def strip(inner):
    return re.sub(r'<span class="kg">(..)</span>', r"\1", inner.replace("<wbr>", ""))


def run(paths):
    pages = {}
    for p in paths:
        src = open(p, encoding="utf-8").read()
        clean = src
        clean = strip(clean)
        pages[p] = (src, clean, [s for s in targets(clean) if JP.search(plain(clean[s[0]:s[1]]))])
    cache = phrases([plain(c[a:b]) for _, c, ss in pages.values() for a, b in ss])
    n = 0
    for p, (src, clean, ss) in pages.items():
        for a, b in reversed(ss):
            clean = clean[:a] + insert(clean[a:b], cache[plain(clean[a:b])]) + clean[b:]
        if clean != src:
            open(p, "w", encoding="utf-8").write(clean)
            n += 1
    print(f"文節の切れ目: {len(pages)}ページ中 {n}ページを書き換え")


if __name__ == "__main__":
    args = sys.argv[1:]
    if not args:
        ls = subprocess.run(["git", "ls-files", "*.html"], cwd=ROOT, capture_output=True, text=True).stdout.split()
        args = [x for x in ls if not x.startswith("tools/") and "文節で折る" in (h := open(os.path.join(ROOT, x), encoding="utf-8").read()) or "footer.css" in h]
    run([os.path.join(ROOT, a) for a in args])
