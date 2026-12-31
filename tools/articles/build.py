"""記事を <記事名>.json(題・説明文・質問など)と <記事名>.body(本文。サイトにページとして出ないよう .html にしない)から丸ごと組み立て、サイトの記事ファイルを書き換える。
使い方: python3 tools/articles/build.py <記事名>
本番の記事を直接直したら、ここの元ファイルにも同じ直しを入れる(作り直すと元ファイルの中身に戻るため)。"""
import json, re, sys, os, html
R = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
A = os.path.dirname(os.path.abspath(__file__))
spec = json.load(open(f'{A}/{sys.argv[1]}.json'))
body = open(f'{A}/{sys.argv[1]}.body').read()
folder, slug = spec['path'].split('/')
tpl_path, tpl_ct = {'score': ('score/bogey-on.html', 'score-bogey-on'), 'rules': ('rules/point.html', 'rules-point')}[folder]
t = open(f'{R}/{tpl_path}').read()
url = f'https://sqore-golf.com/{spec["path"]}.html'
og = f'https://sqore-golf.com/assets/og/ogm_{slug}.jpg'
ct = f'{folder}-{slug}'
t = t.replace(tpl_ct, ct)
def sub(p, r):
    global t
    t2, n = re.subn(p, lambda m: r, t, count=1, flags=re.S)
    assert n == 1, p
    t = t2
e = html.escape
sub(r'<title>.*?</title>', f'<title>{e(spec["title"])}</title>')
sub(r'<meta name="description" content="[^"]*">', f'<meta name="description" content="{e(spec["desc"])}">')
sub(r'<link rel="canonical" href="[^"]*">', f'<link rel="canonical" href="{url}">')
sub(r'<meta property="og:title" content="[^"]*">', f'<meta property="og:title" content="{e(spec["og_title"])}">')
sub(r'<meta property="og:description" content="[^"]*">', f'<meta property="og:description" content="{e(spec["desc"])}">')
sub(r'<meta property="og:url" content="[^"]*">', f'<meta property="og:url" content="{url}">')
sub(r'<meta property="og:image" content="[^"]*">', f'<meta property="og:image" content="{og}">')
sub(r'<meta property="og:image:alt" content="[^"]*">', f'<meta property="og:image:alt" content="{e(spec["manga_alt"])}">')
# 構造化データは全部作り直す
t = re.sub(r'<script type="application/ld\+json">.*?</script>\n', '', t, flags=re.S)
sec = {'score': ('スコア管理機能', 'https://sqore-golf.com/score/'), 'rules': ('ゲームルール解説', 'https://sqore-golf.com/rules/')}[folder]
ld = [
 {"@context": "https://schema.org", "@type": "Article", "image": og, "headline": spec['og_title'], "description": spec['desc'], "inLanguage": "ja",
  "author": {"@type": "Organization", "name": "株式会社クレア"}, "datePublished": spec['date'], "dateModified": spec['date'],
  "publisher": {"@type": "Organization", "name": "SQORE"}, "mainEntityOfPage": url},
 {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
  {"@type": "ListItem", "position": 1, "name": "SQORE", "item": "https://sqore-golf.com/"},
  {"@type": "ListItem", "position": 2, "name": sec[0], "item": sec[1]},
  {"@type": "ListItem", "position": 3, "name": spec['crumb']}]},
 {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
  {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in spec['faq']]}]
lds = ''.join('<script type="application/ld+json">\n' + json.dumps(x, ensure_ascii=False, indent=2) + '\n</script>\n' for x in ld)
t = t.replace('<link rel="stylesheet" href="../rules/rules.css">\n', '<link rel="stylesheet" href="../rules/rules.css">\n' + lds, 1) if folder == 'score' else t.replace('</head>', lds + '</head>', 1)
sub(r'(<nav class="crumb">.*?›.*?› ).*?(</nav>)', None) if False else None
t = re.sub(r'(<nav class="crumb">(?:.*?› ){2}).*?(</nav>)', lambda m: m.group(1) + spec['crumb'] + m.group(2), t, count=1)
faq = '\n'.join(f'  <details>\n    <summary>{q}</summary>\n    <p>{a}</p>\n  </details>' for q, a in spec['faq'])
rel = '\n'.join(f'    <li><a href="{h}">{a}<small>{s}</small></a></li>' for h, a, s in spec['related'])
card = spec['card']
article = f'''<article>
<h1>{spec["h1"]}</h1>
<p class="updated">SQORE編集部 ｜ {spec["date_ja"]}更新</p>

{body.strip()}

<h2>よくある質問</h2>
<div class="faq">
{faq}
</div>

<div class="related">
  <h2>あわせて読む</h2>
  <ul>
{rel}
  </ul>
</div>

<div class="cta">
  <p class="ttl">{card[0]}</p>
  <p>{card[1]}</p>
  <p class="score-note">{card[2]}</p>
  <div class="store-btns">
    <a class="store-badge store-badge-apple" href="https://apps.apple.com/jp/app/id6777357472?pt=128704638&ct={ct}&mt=8">
      <img src="../assets/badge_appstore_ja.svg" alt="App Store からダウンロード" width="136" height="50" loading="lazy" decoding="async">
    </a>
    <a class="store-badge store-badge-google" href="https://play.google.com/store/apps/details?id=com.sqore.app&referrer=utm_source%3Dsqore-golf%26utm_medium%3Dweb%26utm_campaign%3D{ct}">
      <img src="../assets/badge_googleplay_ja.png" alt="Google Play で手に入れよう" width="168" height="65" loading="lazy" decoding="async">
    </a>
    <img class="qr-get" src="../assets/qr_get.svg" alt="スマホで読み取るQRコード" width="74" height="74" loading="lazy" decoding="async">
  </div>
</div>
</article>'''
t, n = re.subn(r'<article>.*?</article>', lambda m: article, t, count=1, flags=re.S)
assert n == 1
for w in [tpl_ct, 'bogey-on', 'ポイント制']:
    pass
open(f'{R}/{spec["path"]}.html', 'w').write(t)
print('ok', spec['path'], len(t))
# 見出しが言葉の途中で折れないように、文節の切れ目を入れる
import os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import jp_breaks
jp_breaks.run([f'{R}/{spec["path"]}.html'])
