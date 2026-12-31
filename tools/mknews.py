#!/usr/bin/env python3
"""お知らせページ news/index.html を news/news.json から作る。

news.json はアプリ(iOS・Android)も読みに来る。中身はここだけで書き、ページは手で直さない。
  items: 新しい順。各項目は
    id     : 一意の文字列(アプリの既読の印。出した後は変えない)
    date   : "yyyy-mm-dd"
    title  : 見出し(アプリのホームの帯にもこのまま出る。短く)
    body   : 本文。改行で段落を分ける
    banner : true ならアプリのホームに帯で1回出す(見る・×で既読)。サイトのトップにも帯で出す
    until  : 任意 "yyyy-mm-dd"。この日を過ぎたら帯を出さない(一覧には残る)。
             サイトのトップは書き出した時点で判定するので、期限を過ぎたら一度走らせ直す
    url    : 任意。くわしいページへのリンク
    below_ios / below_android : 任意 "2.6.5" の形。その版より古いアプリにだけ出す(更新のお願い用)。
             アプリ 2.6.3 / 1.3.3 から効く。それより前の版は無視して全員に出すので注意。
             サイトのトップには、ほかに出すお知らせが無い時に「随時アップデート中」の帯で一番新しい1件を出す

使い方: python3 tools/mknews.py
"""
import datetime
import html
import json
import os
import re

import jp_breaks

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "news", "news.json")
OUT = os.path.join(ROOT, "news", "index.html")
SELF = "https://sqore-golf.com/news/"
TOP = os.path.join(ROOT, "index.html")
TOPNEWS = re.compile(r"<!--TOPNEWS-->.*?<!--/TOPNEWS-->", re.S)
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def load():
    with open(SRC, encoding="utf-8") as f:
        items = json.load(f)["items"]
    ids = set()
    for it in items:
        for k in ("id", "date", "title", "body"):
            assert isinstance(it.get(k), str) and it[k].strip(), f"{k} がない: {it}"
        assert DATE.match(it["date"]), f"date の形: {it['date']}"
        if "until" in it:
            assert DATE.match(it["until"]), f"until の形: {it['until']}"
        if "banner" in it:
            assert isinstance(it["banner"], bool), f"banner は true か false: {it['banner']}"
        if "url" in it:
            assert re.fullmatch(r"https://\S+", str(it["url"])), f"url は https:// から: {it['url']}"
        for k in ("below_ios", "below_android"):
            if k in it:
                assert re.fullmatch(r"\d+(\.\d+)*", str(it[k])), f"{k} の形: {it[k]}"
        assert it["id"] not in ids, f"id の重複: {it['id']}"
        ids.add(it["id"])
    return items


def jp_date(s):
    d = datetime.date.fromisoformat(s)
    return f"{d.year}年{d.month}月{d.day}日"


HEAD = re.compile(r"^【(.+)】$")
# 毎回同じ決まり文句。アプリでは要るが、ページではストアのボタンがあるので出さない
FIXED = ("アップデートすると、次のことができます。", "App Store・Google Playでアップデートしてお使いください。")


def body_html(body):
    """本文を (html, 新機能か) にする。【見出し】と続く文は、できるようになったことの一覧にまとめる。"""
    e = html.escape
    lines = [x.strip() for x in body.split("\n") if x.strip()]
    if not any(HEAD.match(x) for x in lines):
        return "\n".join(f"<p>{e(x)}</p>" for x in lines), False
    lead, feats = [], []
    for x in lines:
        m = HEAD.match(x)
        if m:
            feats.append((m.group(1), []))
        elif x not in FIXED:
            (feats[-1][1] if feats else lead).append(x)
    out = [f"<p>{e(x)}</p>" for x in lead]
    out.append('<ul class="can">')
    for h, ps in feats:
        out.append(f"<li><b>{e(h)}</b>" + "".join(f"<p>{e(x)}</p>" for x in ps) + "</li>")
    out.append("</ul>")
    return "\n".join(out), True


def render(items):
    e = html.escape
    out, month = [], None
    for n, it in enumerate(items):
        d = datetime.date.fromisoformat(it["date"])
        if (d.year, d.month) != month:
            if month:
                out.append("</div>")
            month = (d.year, d.month)
            out.append(f'<h2 class="month">{d.year}年{d.month}月</h2>\n<div class="line">')
        content, feature = body_html(it["body"])
        tag = '<span class="tag">アップデート</span>' if feature else '<span class="tag tag-info">お知らせ</span>'
        new = '<span class="tag tag-new">最新</span>' if n == 0 else ""
        # アプリからお知らせページへ飛ばすための url は、ページ自身には出さない(自分へのリンクになる)
        url = it.get("url", "")
        link = f'\n<p class="more"><a href="{e(url)}">くわしくはこちら</a></p>' if url and not url.startswith(SELF) else ""
        out.append(
            f'<article class="news" id="{e(it["id"])}">\n'
            f'<div class="meta"><time datetime="{e(it["date"])}">{d.month}月{d.day}日</time>{new}{tag}</div>\n'
            f'<h3>{e(it["title"])}</h3>\n{content}{link}\n</article>')
    if month:
        out.append("</div>")
    body = "\n\n".join(out) if out else "<p>いまお知らせはありません。</p>"
    tpl = open(os.path.join(ROOT, "tools", "news_template.tmpl"), encoding="utf-8").read()
    return tpl.replace("<!--NEWS-->", body)


def top_banner(items, today):
    """トップの帯: 帯の印あり・期限内のうち一番新しいもの(同じ日なら上)。
    障害などの全員向けを先に選び、無ければ新機能(below_ あり)を「随時アップデート中」で出す。どちらも無ければ空。"""
    open_ = [it for it in items if it.get("banner") and it.get("until", "9999-12-31") >= today]
    updates = [it for it in open_ if "below_ios" in it or "below_android" in it]
    notices = [it for it in open_ if it not in updates]
    pick = notices or updates
    if not pick:
        return ""
    newest = max(it["date"] for it in pick)
    it = next(it for it in pick if it["date"] == newest)
    e = html.escape
    if notices:
        label, date = "お知らせ", jp_date(it["date"])
    else:
        d = datetime.date.fromisoformat(it["date"])
        label, date = "随時アップデート中", f"{d.month}/{d.day}"
    return (f'<a class="top-news" href="news/#{e(it["id"])}">'
            f'<span class="top-news-label">{label}</span>'
            f'<time datetime="{e(it["date"])}">{date}</time>'
            f'<span class="top-news-title">{e(it["title"])}</span>'
            f'<span class="top-news-arrow" aria-hidden="true">›</span></a>')


if __name__ == "__main__":
    items = load()
    out = render(items)
    with open(OUT, "w", encoding="utf-8") as f:
        f.write(out)
    print("wrote", os.path.relpath(OUT, ROOT))
    today = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9))).date().isoformat()
    top = open(TOP, encoding="utf-8").read()
    assert len(TOPNEWS.findall(top)) == 1, "index.html に <!--TOPNEWS--><!--/TOPNEWS--> が無い"
    top = TOPNEWS.sub(lambda m: "<!--TOPNEWS-->" + top_banner(items, today) + "<!--/TOPNEWS-->", top)
    with open(TOP, "w", encoding="utf-8") as f:
        f.write(top)
    print("wrote index.html")
    jp_breaks.run([OUT, TOP])
