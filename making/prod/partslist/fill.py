"""Works out every formula in a workbook from the formula text itself (only the few functions make.py uses) and stores the result beside it.
python fill.py file.xlsx  -> prints the results; stops on anything it does not know."""
import re, sys, zipfile, pathlib
from openpyxl import load_workbook
from openpyxl.utils import range_boundaries
f=pathlib.Path(sys.argv[1]); wb=load_workbook(f); done={}
def val(ws,a):
    v=wb[ws][a].value
    return ev(ws,a) if isinstance(v,str) and v.startswith('=') else v
def rng(ws,t):
    if '!' in t: ws,t=t.split('!'); ws=ws.strip("'")
    a,b,c,d=range_boundaries(t.replace('$','')); return [val(ws,wb[ws].cell(r,k).coordinate) for r in range(b,d+1) for k in range(a,c+1)]
def crit(ws,t):
    if t.startswith('"'): t=t.strip('"'); return (lambda x:x!=t[2:]) if t.startswith('<>') else (lambda x:x==t)
    w=val(ws,t); return lambda x:x==w
num=lambda v: v if isinstance(v,(int,float)) else 0
def call(ws,fn,args):
    if fn=='SUM': return sum(num(v) for a in args for v in rng(ws,a))
    if fn=='SUMPRODUCT': return sum(num(a)*num(b) for a,b in zip(*(rng(ws,x) for x in args)))
    if fn=='COUNTIF': return sum(map(crit(ws,args[1]),rng(ws,args[0])))
    if fn=='SUMIF': c=crit(ws,args[1]); return sum(num(v) for k,v in zip(rng(ws,args[0]),rng(ws,args[2])) if c(k))
    if fn=='SUMIFS':
        s=rng(ws,args[0]); keep=[True]*len(s)
        for k in range(1,len(args),2): c=crit(ws,args[k+1]); keep=[a and c(v) for a,v in zip(keep,rng(ws,args[k]))]
        return sum(num(v) for a,v in zip(keep,s) if a)
    raise SystemExit(f'unknown function {fn}')
def ev(ws,a):
    if (ws,a) in done: return done[ws,a]
    t=wb[ws][a].value[1:]; total=0
    for part in re.split(r'\+(?![^(]*\))',t):
        m=re.fullmatch(r'([A-Z]+)\((.*)\)',part)
        if m: total+=call(ws,m[1],[x.strip() for x in m[2].split(',')])
        else:
            m=re.fullmatch(r'([A-Z]+\d+)\*([A-Z]+\d+)',part)
            if not m: raise SystemExit(f'cannot read {ws}!{a}: {t}')
            total+=num(val(ws,m[1]))*num(val(ws,m[2]))
    done[ws,a]=round(total,6); return done[ws,a]
for ws in wb.worksheets:
    for row in ws.iter_rows():
        for c in row:
            if isinstance(c.value,str) and c.value.startswith('='): ev(ws.title,c.coordinate)
tmp=f.with_suffix('.tmp'); f.replace(tmp); names=wb.sheetnames; n=0
with zipfile.ZipFile(tmp) as a, zipfile.ZipFile(f,'w',zipfile.ZIP_DEFLATED) as b:
    for i in a.infolist():
        x=a.read(i); m=re.fullmatch(r'xl/worksheets/sheet(\d+)\.xml',i.filename)
        if m:
            t=x.decode('utf-8')
            def put(k):
                global n; n+=1; return f"{k[1]}<v>{done[names[int(m[1])-1],k[2]]}</v>"
            t=re.sub(r'(<c r="([A-Z]+\d+)"[^>]*>\s*<f>[^<]*</f>)\s*(?:<v\s*/>|<v></v>)',put,t); x=t.encode('utf-8')
        b.writestr(i,x)
tmp.unlink(); assert n==len(done),(n,len(done)); print('formulas',n); print({f'{w}!{a}':v for (w,a),v in done.items() if a in('G5','G6','G7','G8') or w!='Parts'})
