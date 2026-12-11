"""記事のマンガから OGP の絵(assets/og/ogm_<名前>.jpg)を作る。
使い方: python3 tools/articles/og.py score/zenshin4 '前進4打は得か損か' [記事 題 ...]"""
import re, os, glob, sys
from PIL import Image, ImageDraw, ImageFont
R=os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); os.chdir(R)
ICON=os.path.expanduser('~/Developer/SQORE/SQORE/Assets.xcassets/AppIcon.appiconset/Icon-1024.png')
FB='/System/Library/Fonts/ヒラギノ角ゴシック W7.ttc'; FH='/System/Library/Fonts/HelveticaNeue.ttc'
a=sys.argv[1:]
if not a or len(a)%2: sys.exit(__doc__)
T=dict(zip(a[::2],a[1::2]))
icon=Image.open(ICON).convert('RGBA').resize((76,76))
mask=Image.new('L',(76,76),0); ImageDraw.Draw(mask).rounded_rectangle((0,0,75,75),17,fill=255); icon.putalpha(mask)
BAND=(0,104,186)
info={}
for art,title in T.items():
    h=open(art+'.html',encoding='utf-8').read()
    m=re.search(r'<img src="[^"]*assets/photo/(manga-[a-z0-9-]+)\.webp"[^>]*? alt="([^"]*)"',h)
    slug,alt=m.group(1),m.group(2); info[art]=(slug,alt)
    im=Image.open(f'assets/photo/{slug}.webp').convert('RGB').resize((1200,675),Image.LANCZOS).crop((0,22,1200,652))
    d=ImageDraw.Draw(im,'RGBA'); d.rectangle((0,500,1200,630),fill=BAND+(240,))
    sz=56
    while True:
        f=ImageFont.truetype(FB,sz)
        if d.textlength(title,font=f)<=860 or sz<=36: break
        sz-=2
    d.text((44,565),title,font=f,fill='white',anchor='lm')
    im.paste(icon,(912,527),icon)
    d.text((1002,548),'SQORE',font=ImageFont.truetype(FH,40,index=1),fill='white',anchor='lm')
    d.text((1003,588),'sqore-golf.com',font=ImageFont.truetype(FH,21),fill=(225,238,250),anchor='lm')
    name=art.split('/')[1]
    im.save(f'assets/og/ogm_{name}.jpg',quality=85,optimize=True,progressive=True)
    # 記事のOGPの指し先
    h2=re.sub(r'assets/og/og_[a-z0-9-]+\.png',f'assets/og/ogm_{name}.png',h)
    h2=re.sub(r'(og:image:alt" content=")[^"]*',lambda x:x.group(1)+alt,h2)
    h2=re.sub(r'(twitter:image:alt" content=")[^"]*',lambda x:x.group(1)+alt,h2)
    pass
