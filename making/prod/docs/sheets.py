"""DATA-SHEET.pdf (two pages) and wiring.pdf (drawings, solder boards, every wire). python sheets.py values.json DOCS_FOLDER"""
import json,sys,csv,pathlib,html
from playwright.sync_api import sync_playwright
V=json.load(open(sys.argv[1],encoding='utf8')); DOCS=pathlib.Path(sys.argv[2]).resolve(); E=html.escape
CSS='''@font-face{font-family:Round;src:url(fonts/Fredoka.woff2);font-weight:300 700}@font-face{font-family:Text;src:url(fonts/Atkinson.woff2);font-weight:200 800}
@font-face{font-family:Code;src:url(fonts/AtkinsonMono.woff2);font-weight:200 800}
*{box-sizing:border-box}body{margin:0;font:9.4pt/1.42 Text,sans-serif;color:#1f2430;-webkit-print-color-adjust:exact}h1,h2{font-family:Round;font-weight:600;line-height:1.1;margin:0}
table{border-collapse:separate;border-spacing:0;width:100%;border:1px solid #dfe3ea;border-radius:9px;overflow:hidden;font-size:8.9pt}td,th{padding:1.35mm 2.4mm;vertical-align:top;text-align:left;border-top:1px solid #e8ebf0}tr:first-child>*{border-top:0}
td:first-child{color:#4a5160;width:31mm}'''
DS=CSS+'''@page{size:Letter;margin:0}.p{width:8.5in;height:11in;padding:12mm 14mm 10mm;position:relative;break-after:page;overflow:hidden}.p:last-child{break-after:auto}
.hero{position:absolute;left:0;top:0;width:100%;height:96mm;object-fit:cover;object-position:50% 50%}.over{position:absolute;left:14mm;top:11mm;color:#fff}.over h1{font-size:34pt}.over p{margin:1.5mm 0 0;font-size:11pt;color:#e6e2dc;max-width:72mm}
.facts{display:grid;grid-template-columns:repeat(4,1fr);gap:3mm;margin-top:89mm}.f{background:#f5f6f8;border-radius:10px;padding:3mm 3.4mm}.f b{display:block;font:600 15pt/1.1 Round}.f span{color:#4a5160;font-size:8.6pt}
h2{font-size:13pt;margin:4.6mm 0 1.8mm}.two{display:grid;grid-template-columns:1fr 1fr;gap:0 6mm;align-items:start}.warn{background:#f4f0fe;border-radius:10px;padding:2.6mm 3.6mm;margin-top:4mm;font-size:8.9pt}
.foot{position:absolute;left:14mm;right:14mm;bottom:6.5mm;color:#8a91a0;font-size:7.8pt;display:flex;justify-content:space-between}img.w{display:block;width:100%}'''
def tab(r): return '<table>'+''.join(f'<tr><td>{E(a)}</td><td>{b}</td></tr>' for a,b in r)+'</table>'
def sec(t,r): return f'<div><h2>{t}</h2>{tab(r)}</div>'
foot=lambda n:f'<div class="foot"><span>Desk Buddy data sheet, {V["date"]}. All sizes in millimetres.</span><span>{n} / 2</span></div>'
ds=f'''<div class="p"><img class="hero" src="pictures/hero-wide.jpg"><div class="over"><h1>Desk Buddy</h1><p>A desk companion that looks at you while you talk.</p></div>
<div class="facts"><div class="f"><b>5.5 inch</b><span>touch screen, edge to edge, 2560 × 1440</span></div><div class="f"><b>300° + 50°</b><span>turns and nods to follow who is speaking</span></div><div class="f"><b>12.5 W</b><span>in normal use, one USB-C cable</span></div><div class="f"><b>1 switch</b><span>cuts power to microphones and camera</span></div></div>
<div class="two">{sec('Body',V['body'])}{sec('Screen',V['screen'])}{sec('Movement',V['movement'])}{sec('Sound and sight',V['senses'])}</div>
<div class="warn"><b>State: a design, not a product.</b> Nobody has built one yet. Sizes come from the finished 3D model, electrical figures from the makers' pages and calculation. No engineer has checked it. Have someone qualified do that before you use it. Don't leave it running alone until the plastic is flame-retardant and it has a fuse and a heat cut-out. Keep it away from small children.</div>{foot(1)}</div>
<div class="p"><img class="w" src="pictures/sizes.png" style="width:164mm;margin:-3mm auto 0">
<div class="two">{sec('Computer',V['computer'])}{sec('Power',V['power'])}{sec('Limits and tests',V['limits'])}{sec('To build it',V['build'])}</div>{foot(2)}</div>'''
WS=CSS+'''@page{size:11in 8.5in;margin:0}.p{width:11in;height:8.5in;padding:9mm 11mm;break-after:page;position:relative;overflow:hidden}.p img{display:block;margin:auto;max-width:100%;max-height:190mm}
@page list{size:11in 8.5in;margin:9mm 11mm}.t{page:list}.t h1{font-size:18pt;margin-bottom:2mm}.t h2{font-size:12pt;margin:5mm 0 1.5mm}.t table{font-size:7.4pt;line-height:1.3}.t td,.t th{padding:.8mm 1.6mm;width:auto!important;color:#1f2430!important}.t th{background:#1f2430;color:#fff!important}.t tr{break-inside:avoid}.t thead{display:table-header-group}
.t td:nth-child(5){white-space:nowrap}.id{font:600 7.4pt Code;white-space:nowrap}.sw{display:inline-block;width:9px;height:9px;border-radius:3px;border:1px solid #6b7484;margin-right:4px;vertical-align:-1px}'''
rows=list(csv.DictReader(open(DOCS/'wiring/connections.csv',encoding='utf-8-sig')))
COL=dict(grey='#8A94A3',red='#D62F2F',black='#1c1e22',orange='#F07C12',white='#fff',green='#1E9E57',blue='#2563D9',purple='#8B45D6',yellow='#E9BB00',brown='#8A4B2A')
def wt(rs):
    h='<table><thead><tr>'+''.join(f'<th>{x}</th>' for x in('Wire','From','To','Carries','Wire','Length','Joined with','Notes'))+'</tr></thead><tbody>'
    for r in rs:
        c=r['colour']; k=next((v for n,v in COL.items() if c.startswith(n)),None); g=r['gauge_awg']; g=g+' AWG ' if g.isdigit() else ''; L=r['length_mm']; n=r['basis_and_note'].replace('Length assumed. ','').replace('Length assumed','').strip(' .')
        if n.startswith('Half of a ready-crimped'): n=''
        h+=f"<tr><td class=id>{E(r['id'])}</td><td>{E(r['from_part'])}: {E(r['from_pin'])}</td><td>{E(r['to_part'])}: {E(r['to_pin'])}</td><td>{E(r['voltage'])}</td><td>"+(f'<span class=sw style="background:{k}"></span>' if k else '')+f"{g}{E(c)}</td><td>{L+'&nbsp;mm' if L.isdigit() else E(L)}</td><td>{E(r['connector'])}</td><td>{E(n)}</td></tr>"
    return h+'</tbody></table>'
G=[('In the base',[r for r in rows if r['id'][0]=='B']),('Through the neck',[r for r in rows if r['id'][0]=='N']),('In the head',[r for r in rows if r['id'][0]=='H']),('Only if test T4b fails',[r for r in rows if r['id'][0]=='X'])]
assert sum(len(g) for _,g in G)==len(rows)
pages=''.join(f'<div class="p"><img src="wiring/{n}.svg"></div>' for n in V['wiring_pages'])
wi=pages+f'<div class="t"><h1>Every wire</h1><p>{len(rows)-1} wires, and one more (X1) that you fit only if test T4b fails. Lengths are estimates: cut 20 mm more and trim. The {sum(r["to_pin"]!="" and "ready" in r["basis_and_note"] for r in rows)} wires at the computer\'s pins (H01 to H09) are halves of ready-crimped leads; go by the pin, because their colours may differ. Nothing has been built or tested yet.</p>'+''.join(f'<h2>{t}</h2>{wt(g)}' for t,g in G)+'</div>'
with sync_playwright() as p:
    b=p.chromium.launch(channel='chrome'); 
    for name,css,body in(('DATA-SHEET',DS,ds),('wiring',WS,wi)):
        t=DOCS/f'_{name}.html'; t.write_text(f'<!doctype html><html lang="en"><meta charset="utf-8"><title>Desk Buddy {"data sheet" if name!="wiring" else "wiring"}</title><style>{css}</style><body>{body}',encoding='utf8')
        g=b.new_page(); g.goto(t.as_uri()); g.evaluate('document.fonts.ready'); g.wait_for_timeout(400); print(name,'broken pictures',g.evaluate("[...document.images].filter(i=>!i.naturalWidth).map(i=>i.src)"))
        if name!='wiring': print('room left on each page (mm)',g.evaluate("[...document.querySelectorAll('.p')].map(p=>{let f=p.querySelector('.foot').getBoundingClientRect().top,m=0;for(const c of p.children)if(!c.classList.contains('foot')&&!c.classList.contains('hero'))m=Math.max(m,c.getBoundingClientRect().bottom);return ((f-m)/3.7795).toFixed(1)})"))
        g.pdf(path=str(DOCS/f'{name}.pdf'),prefer_css_page_size=True,print_background=True,tagged=True,outline=True); t.unlink()
    b.close()
from pypdf import PdfReader
for n in('DATA-SHEET','wiring'): print(n,len(PdfReader(str(DOCS/f'{n}.pdf')).pages),'pages')
