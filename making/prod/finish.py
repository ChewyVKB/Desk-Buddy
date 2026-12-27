"""Take the stage folder into the project, check it, and make the zip."""
import sys,re,shutil,zipfile,pathlib,hashlib,subprocess
S,P=map(pathlib.Path,sys.argv[1:3]); D=S/'prod/stage/docs'; dry='--go' not in sys.argv
assert (D/'blueprints.pdf').exists() or dry,'blueprints missing'
sha=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
old={f.relative_to(P/'docs').as_posix():sha(f) for f in (P/'docs').rglob('*') if f.is_file()}; bak=P/'older/round version/docs'
lost=[n for n,h in old.items() if not((bak/n).exists() and sha(bak/n)==h) and not((D/n).exists() and sha(D/n)==h)]; print('papers that change (Git keeps the old ones):',lost)
r=P/'older/round version/README.md'; print('old README kept:',r.exists() and sha(r)==sha(P/'README.md'))
if dry: sys.exit()
shutil.rmtree(P/'docs'); shutil.copytree(D,P/'docs',ignore=shutil.ignore_patterns('_print*','mix*')); shutil.copy(S/'prod/stage/README.md',P/'README.md')
bad=[]
for f in [P/'README.md',*(P/'docs').glob('*.md'),P/'software/README.md']:
    for l in re.findall(r'\]\(([^)#]+)\)|(?:src|href)="([^"#]+)"',f.read_text('utf8')):
        l=l[0] or l[1]
        if not re.match(r'https?:|mailto:',l) and not (f.parent/l.replace('%20',' ')).exists(): bad.append((f.name,l))
print('broken links:',bad)
z=P/'Desk Buddy kit.zip'; n=0; skip={'older','sketches','making','.git','.gitignore','STATUS.md','__pycache__','.mypy_cache','.ruff_cache','.pytest_cache'}
with zipfile.ZipFile(z,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as o:
    for f in sorted(P.rglob('*')):
        q=f.relative_to(P)
        if f.is_file() and not skip&set(q.parts) and f!=z and q.as_posix()!='.gitattributes': 
            if q.as_posix()=='README.md':
                t=f.read_text('utf8'); t=re.sub(r'\n\nThe earlier round version.*?\n*$','\n',t,flags=re.S); o.writestr('Desk Buddy/README.md',t)
            else: o.write(f,'Desk Buddy/'+q.as_posix())
            n+=1
with zipfile.ZipFile(z) as o: print('zip',n,'files',round(z.stat().st_size/1e6,1),'MB, damaged:',o.testzip()); hits=[i for i in o.namelist() if re.search(rb'C:[/\\]+Users|AppData[/\\]+Local[/\\]+Temp|scratchpad',o.read(i))]; print('personal traces:',hits)
