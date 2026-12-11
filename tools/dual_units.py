"""ゴルフの距離をヤードとメートルの両方で書くための書き足し。
使い方: python3 tools/dual_units.py <ファイル>...
「Nヤード」のすぐ後ろに(メートル)が無ければ「Nヤード(Mメートル)」にする。
表・図の文字の中は短く「(Mm)」。風の「毎秒…m」はさわらない。2回走らせても増えない。"""
import re, sys

YD = 0.9144

def fmt(v):
    m = v * YD
    if m < 10:
        s = f'{m:.1f}'
        return s[:-2] if s.endswith('.0') else s
    return str(round(m))

PAT = re.compile(r'(約)?(\d+(?:\.\d+)?)(?:([〜~])(\d+(?:\.\d+)?))?ヤード(?!（[約0-9])')
SKIP_BEFORE = ('1ヤードの重み',)

def short_ctx(text, pos):
    # 直前の開きタグが text/td/th/tspan なら短い書き方
    i = text.rfind('<', 0, pos)
    tag = re.match(r'</?\s*([a-zA-Z]+)', text[i:i + 20])
    name = tag.group(1).lower() if tag else ''
    if text[i:i + 2] == '</':
        return False
    return name in ('text', 'tspan', 'td', 'th')

def conv(text):
    out, last = [], 0
    for m in PAT.finditer(text):
        if any(text.startswith(s, m.start()) for s in SKIP_BEFORE):
            continue
        a = float(m.group(2))
        meters = fmt(a)
        if m.group(4):
            meters += m.group(3) + fmt(float(m.group(4)))
        unit = 'm' if short_ctx(text, m.start()) else 'メートル'
        pre = '約' if m.group(1) else ''
        out.append(text[last:m.end()])
        out.append(f'（{pre}{meters}{unit}）')
        last = m.end()
    out.append(text[last:])
    return ''.join(out)

def main(paths):
    for p in paths:
        t = open(p, encoding='utf-8').read()
        # 見た目用の style と、構造化データ以外の script は飛ばす
        parts = re.split(r'(<style.*?</style>|<script(?![^>]*ld\+json).*?</script>)', t, flags=re.S)
        n = ''.join(x if i % 2 else conv(x) for i, x in enumerate(parts))
        if n != t:
            open(p, 'w', encoding='utf-8').write(n)
            print(p, len(PAT.findall(t)))

if __name__ == '__main__':
    main(sys.argv[1:])
