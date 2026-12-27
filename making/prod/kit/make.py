"""One page to read the whole build package, made from the same sources as the papers."""
import sys,re,csv,json,html,pathlib
from markdown_it import MarkdownIt
import openpyxl
from PIL import Image
S=pathlib.Path(sys.argv[1]); D=S/'prod/stage/docs'; K=S/'prod/kit'; W=K/'site'; (W/'pictures').mkdir(parents=True,exist_ok=True); e=html.escape
def pic(src,wide,name=None,q=84):
    o=W/'pictures'/((name or pathlib.Path(src).stem)+'.webp'); im=Image.open(src).convert('RGB')
    if im.width>wide: im=im.resize((wide,round(im.height*wide/im.width)),Image.LANCZOS)
    im.save(o,quality=q,method=6); return f'pictures/{o.name}',im.size
md=MarkdownIt('commonmark',{'html':True}).enable(['table','strikethrough'])
def paper(name):
    t=md.render((D/name).read_text('utf8'))
    t=re.sub(r'<li>\s*(<p>)?\[ \] ',lambda m:'<li class="todo">'+(m[1] or ''),t)
    def im(m):
        s,(w,h)=pic(D/m[1],1700); return f'<div class="scroll fig"><img src="{s}" width="{w}" height="{h}" loading="lazy" alt="{m[2]}"></div>'
    t=re.sub(r'<p><img src="([^"]+)" alt="([^"]*)" ?/?></p>',im,t)
    t=re.sub(r'<thead>\s*<tr>(\s*<th[^>]*></th>)+\s*</tr>\s*</thead>','',t)
    def tb(m): n=len(re.findall('<t[hd]',re.search(r'<tr>.*?</tr>',m[0],re.S)[0])); return f'<div class="scroll">{m[0]}</div>' if n<4 else '<div class="scroll wide">'+m[0]+'</div>'
    return re.sub(r'<table>.*?</table>',tb,t,flags=re.S)
def cut(t,pre):
    first,*rest=re.split(r'(?=<h2>)',t); out=[]
    for i,r in enumerate(rest):
        h=re.match(r'<h2>(.*?)</h2>',r,re.S)[1]; out.append((f'{pre}-{i+1}',re.sub('<[^>]+>','',h),r))
    return first,out
g0,G=cut(paper('BUILD-GUIDE.md'),'step'); s0,P=cut(paper('SPEC.md'),'spec')
g0=re.sub(r'<h1>.*?</h1>','',g0); g0=re.sub(r'<div class="scroll fig"><img src="pictures/(hero|exploded)\.webp".*?</div>','',g0); s0=re.sub(r'<h1>.*?</h1>','',s0)
def book(first,parts,tick):
    nav=''.join(f'<a href="#{i}" data-go="{i}"><span class="tick" aria-hidden="true"></span>{e(html.unescape(t))}</a>' for i,t,_ in parts)
    body=''.join(f'<section id="{i}" class="chap">{r}'+(f'<label class="done"><input type="checkbox" id="done-{i}" data-chap="{i}"> <span>This part is done</span></label>' if tick else '')+'</section>' for i,t,r in parts)
    return f'<div class="book"><nav class="side" aria-label="Chapters">{nav}</nav><div class="text">{first}{body}</div></div>'
wb=openpyxl.load_workbook(D/'parts-list.xlsx',data_only=True); rows=[r for r in wb['Parts'].iter_rows(min_row=10,values_only=True) if r[0]]; wl=openpyxl.load_workbook(D/'parts-list.xlsx')['Parts']
links={wl.cell(r,2).value:(wl.cell(r,11).hyperlink.target if wl.cell(r,11).hyperlink else '') for r in range(10,wl.max_row+1)}
def num(x):
    try: return float(x)
    except (TypeError,ValueError): return None
buy='';last=None;total=0
for r in rows:
    if num(r[6]) is None: continue
    if r[0]!=last: buy+=f'<tr class="group"><th colspan="4">{e(str(r[0]))}</th></tr>'; last=r[0]
    u=links.get(r[1]) or ''; a=f'<a href="{e(u)}" target="_blank" rel="noopener">{e(str(r[9]))}</a>' if str(u).startswith('https://') else e(str(r[9] or ''))
    buy+=f'<tr><td><b>{e(str(r[1]))}</b>{"" if r[8]=="Yes" else " <i>optional</i>"}<small>{e(str(r[2] or ""))}{("<br>"+e(str(r[3]))) if r[3] else ""}</small></td><td class="n">{num(r[4]):g}</td><td class="n">${num(r[6]):.2f}</td><td>{a}<small>{e(str(r[11] or ""))}</small></td></tr>'; total+=num(r[6])
pr=''.join(f'<tr><td><b>{e(str(r[1]))}</b><small>{e(str(r[0]))}, {e(str(r[3]))} mm</small></td><td class="n">{r[2]}</td><td class="n">{r[4]} g</td><td>{e(str(r[5]))}<small>Lies on its {e(str(r[6]))}. Supports: {e(str(r[7]))}</small></td></tr>' for r in wb['Printed parts'].iter_rows(min_row=5,values_only=True) if r[0] and str(r[0]).endswith('.stl'))
sc=''.join(f'<tr><td class="n">{r[0]}</td><td><b>{e(str(r[1]))}</b></td><td>{e(str(r[2]))}</td></tr>' for r in wb['Screws'].iter_rows(min_row=5,values_only=True) if r[0])
wires=list(csv.DictReader(open(D/'wiring/connections.csv',encoding='utf-8-sig')))
wr=json.dumps(wires,ensure_ascii=False).replace('<','\\u003c'); print('wire columns',list(wires[0]),'| total',round(total,2))
bl=''
if (D/'blueprints.pdf').exists():
    import pypdfium2 as f
    d=f.PdfDocument(str(D/'blueprints.pdf'))
    for i in range(len(d)):
        im=d[i].render(scale=2100/d[i].get_width()).to_pil().convert('RGB'); o=W/'pictures'/f'sheet-{i+1}.webp'; im.save(o,quality=82,method=6)
        bl+=f'<div class="scroll fig sheet"><img src="pictures/{o.name}" width="{im.width}" height="{im.height}" loading="lazy" alt="Blueprint sheet {i+1}"></div>'
draw=''
for n,t in(('wiring','The whole wiring'),('power','Where the power goes'),('boards','The two solder boards'),('pinout','Every plug and pin')):
    s,(w,h)=pic(D/f'pictures/{n}.png',2400,q=86); draw+=f'<h2>{t}</h2><div class="scroll fig sheet"><img src="{s}" width="{w}" height="{h}" loading="lazy" alt="{t}"></div>'
hw,_=pic(D/'pictures/hero-wide.jpg',2200,q=86); ex,(ew,eh)=pic(D/'pictures/exploded.jpg',1800); sz,(sw,sh)=pic(D/'pictures/sizes.png',2000,q=86)
t=(K/'page.html').read_text('utf8')
for k,v in dict(GUIDE=book(g0,G,True),SPEC=book(s0,P,False),BUY=buy,PRINTED=pr,SCREWS=sc,WIRES=wr,SHEETS=bl,DRAW=draw,CHAPS=str(len(G)),NWIRES=str(len(wires)-1),SW=str(sw),SH=str(sh)).items(): t=t.replace('{{'+k+'}}',v)
assert '{{' not in t,re.findall(r'\{\{.*?\}\}',t); (W/'index.html').write_text(t,'utf8',newline='\n')
print('links to files:',set(re.findall(r'href="(?!#|https?://)([^"]*)"',t))); print('guide chapters',len(G),'spec',len(P),'sheets',bl.count('<img'),'page KB',len(t)//1024,'pictures KB',sum(x.stat().st_size for x in (W/'pictures').iterdir())//1024)
