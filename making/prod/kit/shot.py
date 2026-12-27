import pathlib
from playwright.sync_api import sync_playwright
u=(pathlib.Path(__file__).parent/'site/index.html').as_uri()
with sync_playwright() as p:
    b=p.chromium.launch(channel='chrome',headless=True,args=['--disable-gpu'])
    for n,w,h,dark,views in(('d',1280,860,False,('overview','blueprints','files','step-1')),('n',720,900,True,('overview','spec-3')),('m',390,800,False,('blueprints','files','spec-2'))):
        c=b.new_context(viewport={'width':w,'height':h},color_scheme='dark' if dark else 'light'); g=c.new_page(); er=[]; g.on('pageerror',lambda x:er.append(str(x)))
        for v in views:
            g.goto('about:blank'); g.goto(u+'#'+v if v!='overview' else u); g.wait_for_timeout(500); g.screenshot(path=f'shot-{n}-{v}.png'); print(n,v,'too wide' if g.evaluate('document.documentElement.scrollWidth>innerWidth') else 'ok',er)
    b.close()
