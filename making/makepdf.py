"""Markdown + guide.css -> PDF through Chrome, standing in for the Pandoc and WeasyPrint command."""
import sys, pathlib, re
from markdown_it import MarkdownIt
from playwright.sync_api import sync_playwright
md=pathlib.Path(sys.argv[1]); out=pathlib.Path(sys.argv[2]); title=sys.argv[3]
body=MarkdownIt('commonmark',{'html':True}).enable(['table','strikethrough']).render(md.read_text(encoding='utf-8'))
body=re.sub(r'<li>\s*(<p>)?\[ \] ',lambda m:'<li class="todo">'+(m[1] or ''),body)
page=md.parent/f'_print_{out.stem}.html'; page.write_text(f'<!doctype html><html lang="en"><meta charset="utf-8"><title>{title}</title><link rel="stylesheet" href="guide.css"><body>{body}</body></html>',encoding='utf-8')
try:
    with sync_playwright() as p:
        b=p.chromium.launch(channel='chrome',headless=True); g=b.new_page(); g.goto(page.as_uri()); g.evaluate('document.fonts.ready'); g.wait_for_timeout(400)
        g.evaluate('''()=>{
          for(const t of document.querySelectorAll('table')){ if([...t.querySelectorAll('thead th')].every(h=>!h.textContent.trim())) t.tHead?.remove(); }
          for(const c of document.querySelectorAll('td')) if(/^[<\\d.]+ ?(%|g)$/.test(c.textContent.trim())) c.style.whiteSpace='nowrap';
          for(const c of document.querySelectorAll('th')) if(c.textContent.trim().length<13) c.style.whiteSpace='nowrap';
          for(const c of document.querySelectorAll('td:first-child')) if(/^[A-Z]{1,2}-?\\d+[a-z]?$/.test(c.textContent.trim())) c.style.whiteSpace='nowrap';
          for(const p of document.querySelectorAll('pre')){ const all=[p,...p.querySelectorAll('code')]; for(const e of all) e.style.whiteSpace='pre';
            let s=parseFloat(getComputedStyle(p.querySelector('code')??p).fontSize), least=s*.72;
            const wide=()=>p.scrollWidth>p.clientWidth+1; while(wide()&&s>least){ s-=.25; for(const e of all) e.style.fontSize=s+'px'; }
            if(wide()) for(const e of all){ e.style.whiteSpace='pre-wrap'; e.style.fontSize=''; } } }''')
        broken=g.evaluate("[...document.images].filter(i=>!i.naturalWidth).map(i=>i.src)"); print('broken pictures',broken)
        g.pdf(path=str(out),prefer_css_page_size=True,print_background=True,tagged=True,outline=True); b.close()
finally: page.unlink()
from pypdf import PdfReader; print(out.name,len(PdfReader(str(out)).pages),'pages',out.stat().st_size//1024,'KB')
