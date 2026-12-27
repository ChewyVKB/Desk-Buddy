"""Small drawing helper shared by draw_wiring.py, draw_power.py and draw_pinout.py: boxes, wires with round corners, text that
is measured with the real fonts, and a check that no text touches another text, a wire or the edge of its box."""
import base64, html, math, pathlib, sys
from PIL import ImageFont
HERE = pathlib.Path(__file__).parent
sys.stdout.reconfigure(encoding="utf-8")
DOCS = HERE.parent.parent.parent / "docs/fonts"
TTF = HERE.parent.parent / "fonts"
F = {"head": str(TTF / "fredoka_Fredoka.ttf"), "text": str(TTF / "atkinsonhyperlegiblenext_AtkinsonHyperlegibleNext.ttf")}
_cache = {}
def width(t, size, kind="text", bold=False):
    k = (kind, bold)
    if k not in _cache:
        f = ImageFont.truetype(F[kind], 200)
        try: f.set_variation_by_axes([700 if bold else 400] if len(f.get_variation_axes()) == 1 else [600 if bold else 500, 100])
        except Exception: pass
        _cache[k] = f
    return _cache[k].getlength(t) * size / 200

class Sheet:
    def __init__(s, w, h, title):
        s.w, s.h, s.o, s.texts, s.segs, s.boxes, s.areas, s.title = w, h, [], [], [], [], [], title
    def raw(s, x): s.o.append(x)
    def text(s, x, y, t, size=20, anchor="start", fill="#1F2430", bold=False, kind="text", check=True, halo=False):
        w = width(t, size, kind, bold)
        x0 = x - (w / 2 if anchor == "middle" else w if anchor == "end" else 0)
        if check: s.texts.append((x0, y - size * .74, x0 + w, y + size * .2, t))
        fam = "Fredoka,Nunito,Arial,sans-serif" if kind == "head" else "'Atkinson Hyperlegible Next',Nunito,Arial,sans-serif"
        wt = (600 if bold else 500) if kind == "head" else (700 if bold else 400)
        h = ' stroke="#fff" stroke-width="5" stroke-linejoin="round" paint-order="stroke"' if halo else ""
        s.raw(f'<text x="{x:g}" y="{y:g}" font-family="{fam}" font-size="{size:g}" font-weight="{wt}" fill="{fill}" text-anchor="{anchor}"{h}>{html.escape(t)}</text>')
    def rect(s, x, y, w, h, fill="#fff", stroke="#C9CFDA", sw=2, r=14, dash=""):
        d = f' stroke-dasharray="{dash}"' if dash else ""
        s.raw(f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" rx="{r}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{d}/>')
    def box(s, x, y, w, h, title, lines=(), fill="#fff", stroke="#9AA3B2", tsize=23, size=20, tfill="#1F2430", r=14, dash=""):
        s.rect(x, y, w, h, fill, stroke, 2, r, dash); s.boxes.append((x, y, x + w, y + h, title))
        gap = size + 4; total = tsize + gap * len(lines); ty = y + (h - total) / 2 + tsize * .82
        n = len(s.texts)
        if title: s.text(x + w / 2, ty, title, tsize, "middle", tfill, True, "head")
        for i, l in enumerate(lines): s.text(x + w / 2, ty + gap * (i + 1), l, size, "middle", "#4A5160")
        for b in s.texts[n:]:
            if b[0] < x + 5 or b[2] > x + w - 5 or b[1] < y + 2 or b[3] > y + h - 2: print(f"  TOO BIG for its box: {b[4]!r} by {max(x+5-b[0], b[2]-x-w+5, y+2-b[1], b[3]-y-h+2):.0f}")
    def note(s, x, y, w, h, lines, size=20, fill="#FFF4E6", stroke="#F07C12", step=27):
        s.rect(x, y, w, h, fill, stroke, 1.5, 14)
        for i, l in enumerate(lines):
            s.text(x + 14, y + 29 + step * i, l, size)
            if s.texts[-1][2] > x + w - 8 or s.texts[-1][3] > y + h: print("  TOO BIG for the note:", l)
    def path(s, pts, r=12):
        d = f"M{pts[0][0]:g} {pts[0][1]:g}"
        for a, b, c in zip(pts, pts[1:], pts[2:]):
            la, lc = math.dist(a, b), math.dist(b, c); k = min(r, la / 2, lc / 2)
            p = [b[i] + (a[i] - b[i]) / la * k for i in (0, 1)]; q = [b[i] + (c[i] - b[i]) / lc * k for i in (0, 1)]
            d += f" L{p[0]:g} {p[1]:g} Q{b[0]:g} {b[1]:g} {q[0]:g} {q[1]:g}"
        return d + f" L{pts[-1][0]:g} {pts[-1][1]:g}"
    def wire(s, pts, col, w=5, dash="", casing=True, r=12, glow=None, cap="butt", check=True):
        d = s.path(pts, r)
        if glow: s.raw(f'<path d="{d}" fill="none" stroke="{glow}" stroke-width="{w+16}" stroke-linecap="round"/>')
        if casing: s.raw(f'<path d="{d}" fill="none" stroke="#fff" stroke-width="{w+6}"/>')
        if col.upper() == "#FFFFFF": s.raw(f'<path d="{d}" fill="none" stroke="#4A5160" stroke-width="{w+3}"/>')     # a white wire needs an outline
        ds = f' stroke-dasharray="{dash}"' if dash else ""
        s.raw(f'<path d="{d}" fill="none" stroke="{col}" stroke-width="{w}" stroke-linecap="{cap}"{ds}/>')
        if check:
            for a, b in zip(pts, pts[1:]): s.segs.append((min(a[0], b[0]) - w / 2, min(a[1], b[1]) - w / 2, max(a[0], b[0]) + w / 2, max(a[1], b[1]) + w / 2))
    def side(s, pts, d):
        """The same square-cornered line moved sideways by d."""
        n = []
        for a, b in zip(pts, pts[1:]):
            l = math.dist(a, b); n.append((-(b[1] - a[1]) / l * d, (b[0] - a[0]) / l * d))
        out = [(pts[0][0] + n[0][0], pts[0][1] + n[0][1])]
        for i in range(1, len(pts) - 1): out.append((pts[i][0] + n[i - 1][0] + n[i][0], pts[i][1] + n[i - 1][1] + n[i][1]) if n[i - 1] != n[i] else (pts[i][0] + n[i][0], pts[i][1] + n[i][1]))
        return out + [(pts[-1][0] + n[-1][0], pts[-1][1] + n[-1][1])]
    def pair(s, pts, a, b, w=5, gap=8, glow=None):
        if glow: s.raw(f'<path d="{s.path(pts)}" fill="none" stroke="{glow}" stroke-width="{2*w+gap+14}" stroke-linecap="round"/>')
        s.raw(f'<path d="{s.path(pts)}" fill="none" stroke="#fff" stroke-width="{2*w+gap+4}"/>')
        s.wire(s.side(pts, -gap / 2), a, w, casing=False); s.wire(s.side(pts, gap / 2), b, w, casing=False)
    def bundle(s, pts, cols, w=5, gap=9):
        """Several wires side by side, first colour on the left when looking along the line."""
        n = len(cols); s.raw(f'<path d="{s.path(pts)}" fill="none" stroke="#fff" stroke-width="{(n-1)*gap+w+8}"/>')
        for i, c in enumerate(cols): s.wire(s.side(pts, ((n - 1) / 2 - i) * gap) if n > 1 else pts, c, w, casing=False)
    def dot(s, x, y, col, r=7): s.raw(f'<circle cx="{x:g}" cy="{y:g}" r="{r}" fill="{col}" stroke="#fff" stroke-width="2"/>')
    def tag(s, x, y, t, fill="#1F2430", size=20, col="#fff", anchor="middle"):
        w = width(t, size, "text", True) + 16; x0 = x - (w / 2 if anchor == "middle" else 0 if anchor == "start" else w)
        s.raw(f'<rect x="{x0:g}" y="{y-size*.86:g}" width="{w:g}" height="{size*1.24:g}" rx="8" fill="{fill}"/>')
        s.text(x0 + w / 2, y, t, size, "middle", col, True)
    def check(s):
        bad = 0; hit = lambda a, b, m=1: a[0] < b[2] - m and b[0] < a[2] - m and a[1] < b[3] - m and b[1] < a[3] - m
        for i, a in enumerate(s.texts):
            if a[0] < 8 or a[2] > s.w - 8 or a[1] < 4 or a[3] > s.h - 4: print("  OFF THE PAGE:", a[4]); bad += 1
            for b in s.texts[i + 1:]:
                if hit(a, b): print("  TEXT ON TEXT:", a[4], "|", b[4]); bad += 1
            covered = any(a[0] >= b[0] and a[2] <= b[2] and a[1] >= b[1] and a[3] <= b[3] for b in s.boxes)   # boxes are drawn over wires
            for g in s.segs:
                if not covered and hit(a, g): print("  WIRE THROUGH TEXT:", a[4], [round(v) for v in g]); bad += 1
            for b in s.areas:
                if hit(a, b) and (a[0] < b[0] + 10 or a[2] > b[2] - 10): print("  OUT OF ITS PANEL:", a[4]); bad += 1
            for b in s.boxes:
                inside = a[0] >= b[0] - 1 and a[2] <= b[2] + 1 and a[1] >= b[1] - 1 and a[3] <= b[3] + 1
                if hit(a, b, 2) and not inside: print("  TEXT OVER A BOX EDGE:", a[4], "|", b[4]); bad += 1
        return bad
    def save(s, name):
        def font(file, fam, w): return f'@font-face{{font-family:"{fam}";font-weight:{w};src:url(data:font/woff2;base64,{base64.b64encode((DOCS/file).read_bytes()).decode()}) format("woff2")}}'
        css = font("Fredoka.woff2", "Fredoka", "300 700") + font("Atkinson.woff2", "Atkinson Hyperlegible Next", "200 800")
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {s.w} {s.h}" width="{s.w}" height="{s.h}"><title>{html.escape(s.title)}</title>'
               f'<style>{css}</style><rect width="{s.w}" height="{s.h}" fill="#fff"/>' + "\n".join(s.o) + "</svg>\n")
        (HERE / f"{name}.svg").write_text(svg, encoding="utf-8", newline="\n")
        bad = s.check(); shot(name, s.w, s.h); print(f"{name}: {bad} problems, {len(svg)//1024} KB")
def shot(name, w, h):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        try: b = p.chromium.launch()
        except Exception: b = p.chromium.launch(channel="chrome")
        g = b.new_page(viewport={"width": w, "height": h}, device_scale_factor=1.5)
        g.goto((HERE / f"{name}.svg").as_uri()); g.wait_for_timeout(400); g.screenshot(path=str(HERE / f"{name}.png")); b.close()
