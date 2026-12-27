"""Makes the website: the build kit page, the simulator and the files to download.

    python website.py            builds it in prod/website, to look at on this PC
    python website.py --branch   the same, then stores it as one commit on the branch "website" (nothing is uploaded)

Run build.py --go first. On GitHub: Settings, Pages, deploy from a branch, "website", folder "/ (root)"."""
import os, pathlib, re, shutil, subprocess, sys, tempfile
M = pathlib.Path(__file__).resolve().parent; P = M.parent; W = M / 'prod/website'; K = M / 'prod/kit/site'
REPO = 'https://github.com/ChewyVKB/Desk-Buddy'; HOME = 'https://chewyvkb.github.io/Desk-Buddy/'
subprocess.run([sys.executable, '-X', 'utf8', str(M / 'prod/kit/make.py'), str(M)], check=True)
if W.exists(): shutil.rmtree(W)
shutil.copytree(K, W, ignore=shutil.ignore_patterns('hero.webp'))
for d in ('simulator', 'enclosure/print'): shutil.copytree(P / d, W / d, ignore=shutil.ignore_patterns('tools', '__pycache__', 'desktop.ini'))
for f in ('docs/BUILD-GUIDE.pdf', 'docs/blueprints.pdf', 'docs/wiring.pdf', 'docs/DATA-SHEET.pdf', 'docs/SPEC.pdf', 'docs/parts-list.xlsx', 'enclosure/desk_buddy.step', 'enclosure/front-film.dxf'):
    (W / f).parent.mkdir(parents=True, exist_ok=True); shutil.copy(P / f, W / f)
shutil.copytree(P / 'docs/fonts', W / 'fonts')
# the simulator only needs the two bundles, not the hundreds of small files they were made from
for f in list((W / 'simulator/robot').glob('*')):
    if f.name not in ('shadow.webp', 'glow.webp', '0_8.webp', 'under_0_8.webp'): f.unlink()     # the last two are the first frame, shown before the bundle is there
shutil.rmtree(W / 'simulator/voice')

from PIL import Image
def pic(name, wide, q=84):
    im = Image.open(P / 'docs/pictures' / name).convert('RGB'); im = im.resize((wide, round(im.height * wide / im.width)), Image.LANCZOS) if im.width > wide else im
    o = W / 'pictures' / (pathlib.Path(name).stem + '.webp'); im.save(o, quality=q, method=6); return f'src="pictures/{o.name}" width="{im.width}" height="{im.height}"'
for n in ('follows.webp', 'screens.webp'): shutil.copy(P / 'docs/pictures' / n, W / 'pictures' / n)
Image.open(P / 'docs/pictures/desk.jpg').resize((1200, 540), Image.LANCZOS).save(W / 'pictures/share.jpg', quality=86)
size = lambda n: 'width="%d" height="%d"' % Image.open(W / 'pictures' / n).size
SHOTS = [('french.jpg', 'Language practice.', 'Conversation and pronunciation, in French so far', 'The robot on a desk, smiling, with a French sentence on its screen'), ('quiz.jpg', 'Quizzes and flashcards', 'with spaced repetition', 'A biology question with four answers on the screen'),
         ('maths.jpg', 'Homework help,', 'one step at a time', 'The chain rule worked out on the screen'), ('photo.jpg', 'Photos and videos', 'as large as the screen', 'A photo of a lighthouse over the whole screen'),
         ('night.jpg', 'Night mode', 'with a dim screen and a ring of light in the base', 'The robot in a dark room, its base glowing'), ('back.jpg', 'One cable,', 'at the back', 'The back of the white head, with slots for air')]
gallery = '<h2>It follows the conversation</h2><p class="lead">Four microphones find the direction of a voice and a camera finds faces. The head turns 150° to each side, 35° up and 15° down.</p><img class="pic" src="pictures/follows.webp" ' + size('follows.webp') + ' alt="The robot turning between two people as they talk">' \
    + '<h2>Features</h2><div class="shots">' + ''.join(f'<figure><img {pic(n, 1000)} loading="lazy" alt="{alt}"><figcaption><b>{a}</b> {b}</figcaption></figure>' for n, a, b, alt in SHOTS) + '</div>' \
    + '<h2>On its screen</h2><img class="pic plain" src="pictures/screens.webp" ' + size('screens.webp') + ' loading="lazy" alt="Nine things on its screen: a flashcard, a quiz, maths, a photo, a video, the calendar, a timer, music and the weather">' \
    + '<p>Nothing is sent without a touch or a spoken yes, and spending always needs a touch. A switch on the base cuts the power to the microphones and the camera.</p>'
t = (W / 'index.html').read_text('utf8')
def swap(a, b, times=1):
    global t
    assert t.count(a) == times, (t.count(a), a[:90]); t = t.replace(a, b)
i = t.index('<link rel="preconnect"'); j = t.index('<style>', i)
face = lambda name, file, weight, style='normal': f"@font-face{{font-family:'{name}';src:url(fonts/{file}) format('woff2');font-weight:{weight};font-style:{style};font-display:swap}}"
t = t[:i] + f'''<meta name="description" content="An open desk robot with a wide touch screen for a face. Try it in the browser, then print and build one.">
<meta property="og:title" content="Desk Buddy"><meta property="og:description" content="An open desk robot with a wide touch screen for a face. Try it in the browser, then build one."><meta property="og:type" content="website"><meta property="og:url" content="{HOME}"><meta property="og:image" content="{HOME}pictures/share.jpg"><meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Crect width='32' height='32' rx='9' fill='%23101014'/%3E%3Cellipse cx='11' cy='16' rx='3' ry='5' fill='%23dfe6ff'/%3E%3Cellipse cx='21' cy='16' rx='3' ry='5' fill='%23dfe6ff'/%3E%3C/svg%3E">
''' + t[j:].replace('<style>', '<style>\n' + face('Fredoka', 'Fredoka.woff2', '300 700') + face('Atkinson Hyperlegible Next', 'Atkinson.woff2', '200 800') + face('Atkinson Hyperlegible Next', 'Atkinson-Italic.woff2', '200 800', 'italic') + face('Atkinson Hyperlegible Mono', 'AtkinsonMono.woff2', '200 800'), 1)
t = re.sub(r'<meta name="claude:search"[^>]*>\n', '', t)
swap('<title>Desk Buddy build kit</title>', '<title>Desk Buddy: an open desk robot to build</title>')
swap('</style>', '''.acts{display:flex;flex-wrap:wrap;gap:12px}.go.two{background:rgb(0 0 0/.28);color:#fff}
.lead{max-width:60ch}.pic{display:block;width:100%;height:auto;border-radius:20px;margin:0 0 18px}.pic.plain{border-radius:0}
.shots{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:28px 22px}.shots figure{margin:0}.shots img{display:block;width:100%;height:auto;border-radius:20px}.shots figcaption{padding:10px 2px 0}
@media(max-width:820px){.shots{grid-template-columns:repeat(2,minmax(0,1fr));gap:20px 14px}}@media(max-width:460px){.shots{grid-template-columns:minmax(0,1fr)}}
</style>''')
swap('<a class="go" href="#build">Start building</a>', '<div class="acts"><a class="go" href="simulator/">Try it in the browser</a><a class="go two" href="#build">Build one</a></div>')
swap('<a href="#overview">Overview</a>', '<a href="#overview">Overview</a><a href="simulator/">Try it</a>')
swap("t.hash==='#'+v.id", "t.getAttribute('href')==='#'+v.id")
swap('<h2>What goes into it</h2>', gallery + '<h2>What goes into it</h2>')
swap('<h2>No robot has been built yet</h2><ul>', '<h2>No robot has been built yet</h2><ul><li>Every picture here is computer-made.</li>')
i = t.index('<h2>The files that go with this page</h2>'); j = t.index('</div></div>\n</main>', i)
rows = [('docs/BUILD-GUIDE.pdf', 'Build guide', 'Every step, with a test after each part'), ('docs/parts-list.xlsx', 'Parts list', 'What to buy, sorted by shop, with every printed part and screw'), ('docs/blueprints.pdf', 'Blueprints', '24 drawings with sizes'), ('docs/wiring.pdf', 'Wiring', 'Drawings, solder boards and every wire'),
        ('docs/DATA-SHEET.pdf', 'Data sheet', 'The robot on two pages'), ('docs/SPEC.pdf', 'Specification', 'All the technical detail'), ('enclosure/desk_buddy.step', '3D model', 'The whole robot for CAD programs'), ('enclosure/front-film.dxf', 'Front film', 'The outline of the clear film'),
        (REPO + '/tree/main/enclosure/print', 'Print files', 'All parts, already turned the right way up'), (REPO + '/tree/main/software', 'Software', "The robot's program, the hub for a home server, and their tests"), (REPO + '/archive/refs/heads/main.zip', 'Everything in one zip', 'The whole project, with the program to try on a Windows PC')]
t = t[:i] + '<h2>Downloads</h2><div class="scroll"><table><thead><tr><th>File</th><th>What it is</th></tr></thead><tbody>' + ''.join(f'<tr><td><a href="{u}"><b>{n}</b></a></td><td>{d}</td></tr>' for u, n, d in rows) + '</tbody></table></div><h2>Licence</h2><p>Free to use, change, share and sell, as long as the credit stays: <b>Desk Buddy by ChewyVKB</b>. The software is under the MIT licence, the design and the papers are under <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>. Fonts, KaTeX and the recorded voice have terms of their own. <a href="' + REPO + '/blob/main/LICENSE.md">All the details</a></p><div>' + t[j:]
for f in sorted((W / 'enclosure/print').glob('*.stl')):     # each piece in the table of printed parts leads to its file
    t = re.sub(r'<td><b>([^<]*)</b><small>' + re.escape(f.name) + r'(?=[, ])', rf'<td><a href="enclosure/print/{f.name}"><b>\1</b></a><small>{f.name}', t)
print('print files linked:', t.count('href="enclosure/print/'))
(W / 'index.html').write_text(t, 'utf8', newline='\n')
s = W / 'simulator/index.html'; q = s.read_text('utf8'); a = '<h1>Desk Buddy</h1>'; assert q.count(a) == 1
q = q.replace(a, a + '\n      <a class="build" href="../">Build one</a>').replace('</head>', '<style>.build{display:inline-flex;align-items:center;height:52px;padding:0 22px;border-radius:26px;background:rgb(0 0 0/.2);color:#fff;font:500 16px/1 Round,system-ui,sans-serif;text-decoration:none;white-space:nowrap}.build:focus-visible{outline:3px solid #fff;outline-offset:2px}@media(max-width:640px){.build{height:44px;padding:0 14px;background:none;text-decoration:underline;text-underline-offset:4px;order:2}}</style>\n</head>')
s.write_text(q, 'utf8', newline='\n'); (W / '.nojekyll').write_text('')
bad = [u for u in re.findall(r'(?:href|src)="([^"#]+)"', t) if not re.match(r'https?:|data:|mailto:', u) and not (W / u.replace('%20', ' ')).exists()]
print('broken links:', bad, '| files', sum(f.is_file() for f in W.rglob('*')), '| MB', round(sum(f.stat().st_size for f in W.rglob('*') if f.is_file()) / 1e6, 1)); assert not bad
if '--branch' in sys.argv:
    def git(*a, cwd=P, **k): return subprocess.run(['git', *a], cwd=cwd, check=True, capture_output=True, text=True, **k).stdout.strip()
    with tempfile.TemporaryDirectory() as d:
        env = {**os.environ, 'GIT_DIR': str(P / '.git'), 'GIT_WORK_TREE': str(W), 'GIT_INDEX_FILE': str(pathlib.Path(d) / 'index')}; git('-c', 'core.autocrlf=false', 'add', '-A', '-f', '.', cwd=W, env=env); tree = git('write-tree', env=env)
    old = subprocess.run(['git', 'rev-parse', '-q', '--verify', 'refs/heads/website'], cwd=P, capture_output=True, text=True).stdout.strip()
    if old and git('rev-parse', old + '^{tree}') == tree: print('website branch: no change')
    else: c = git('commit-tree', tree, *(['-p', old] if old else []), '-m', 'Website, made from ' + git('rev-parse', '--short', 'HEAD')); git('update-ref', 'refs/heads/website', c); print('website branch:', c[:7])
