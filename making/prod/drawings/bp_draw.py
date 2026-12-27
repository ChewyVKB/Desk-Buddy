"""Paper side of the blueprint tool: lines, text, arrows, hatching, frame and title block, collision checks, PDF and PNG.
Paper millimetres, origin bottom left, y up. Nothing here knows about the 3D model."""
import os, math
import numpy as np, cv2
import pymupdf
from shapely.geometry import Polygon, LineString, MultiLineString, Point, box as sbox
from shapely.ops import unary_union
from shapely import affinity

K = 72 / 25.4; RES = 4; F = math.sqrt(2)                            # F: the sheets are laid out on 420 x 297 and written at 1/F of that, on A4
GS = '△'                                                            # stands in a text for the drawn sign "assumed size" (a triangle with a question mark)
#                                            # points per mm; raster cells per mm for the collision map
TXT, SMALL, BIG = 4.3, 3.7, 7.0                                    # letter sizes in mm (em); SMALL is the smallest allowed: 7 pt when A3 is printed on Letter
W_OBJ, W_THIN, W_DIM, W_HAT, W_CUT = .45, .28, .2, .15, .62        # line widths in mm
HID = (2.4, 1.2); CEN = (7, 1.5, 1.2, 1.5); PHA = (7, 1.3, 1.2, 1.3, 1.2, 1.3)
HERE = os.path.dirname(os.path.abspath(__file__))

def fonts():
    d = os.path.join(HERE, 'cache', 'fonts'); os.makedirs(d, exist_ok=True); out = []
    for name, w in (('regular', 400), ('bold', 640)):
        f = os.path.join(d, name + '.ttf')
        if not os.path.exists(f):
            from fontTools.ttLib import TTFont; from fontTools.varLib import instancer
            src = 'C:/Windows/Fonts/bahnschrift.ttf'
            if os.path.exists(src):
                t = instancer.instantiateVariableFont(TTFont(src), {'wght': w, 'wdth': 100})
                for r in t['name'].names:
                    if r.nameID in (1, 4, 6, 16): r.string = 'Blueprint' + name.capitalize()
                t.save(f)
            else:
                import matplotlib; f = os.path.join(os.path.dirname(matplotlib.__file__), 'mpl-data/fonts/ttf', 'DejaVuSans%s.ttf' % ('-Bold' if w > 500 else ''))
        out.append((f, pymupdf.Font(fontfile=f)))
    return out
FONTS = fonts()
def tw(s, size, bold=False): n = s.count(GS); return FONTS[bold][1].text_length(s.replace(GS, ''), fontsize=size) + n * size * 1.12
CAP = .71                                                          # capital height / letter size

def link(L, tol=2e-3, bend=.95):
    """Joins short pieces that run on smoothly, so dashes flow and files stay small."""
    L = [np.asarray(p, float) for p in L]; ends = {}
    key = lambda q: (round(q[0] / tol / 4), round(q[1] / tol / 4)); alive = dict(enumerate(L))
    def tan(p, e): v = p[0] - p[1] if e == 0 else p[-1] - p[-2]; return v / (np.linalg.norm(v) or 1)
    for i, p in alive.items():
        for e in (0, -1): ends.setdefault(key(p[e]), []).append((i, e))
    for k in list(ends):
        q = [(i, e) for i, e in ends[k] if i in alive]
        if len(q) != 2 or q[0][0] == q[1][0]: continue
        (i, a), (j, b) = q; P, Q = alive[i], alive[j]
        if key(P[a]) != k or key(Q[b]) != k or tan(P, a) @ tan(Q, b) > -bend: continue
        P2 = P[::-1] if a == 0 else P; Q2 = Q if b == 0 else Q[::-1]; new = np.concatenate([P2, Q2[1:]]); del alive[j]; alive[i] = new
        for e in (0, -1):
            kk = key(new[e]); ends[kk] = [t for t in ends.get(kk, []) if t[0] not in (i, j)] + [(i, e)]
    return list(alive.values())

class Cover:
    """Remembers where lines already are, so a hidden edge exactly behind another edge is not drawn twice."""
    def __init__(s, x0, y0, x1, y1, cell=.14): s.o = np.array([x0 - 1, y0 - 1]); s.c = cell; s.m = np.zeros((12, int((y1 - y0 + 2) / cell) + 4, int((x1 - x0 + 2) / cell) + 4), bool)
    def _s(s, p):
        d = np.diff(p, axis=0); L = np.hypot(*d.T); t = np.concatenate([[0], np.cumsum(L)]); n = max(2, int(t[-1] / .12) + 1); u = np.linspace(0, t[-1], n); q = np.stack([np.interp(u, t, p[:, 0]), np.interp(u, t, p[:, 1])], 1)
        g = np.gradient(q, axis=0); b = np.round(np.arctan2(g[:, 1], g[:, 0]) / math.pi * 12).astype(int) % 12; ij = np.clip(((q - s.o) / s.c).astype(int), 1, [s.m.shape[2] - 2, s.m.shape[1] - 2]); return q, b, ij
    def add(s, p):
        _, b, ij = s._s(p)
        for db in (-1, 0, 1):
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1): s.m[(b + db) % 12, ij[:, 1] + dy, ij[:, 0] + dx] = True
    def new(s, p, least=.7):
        q, b, ij = s._s(p); seen = s.m[b, ij[:, 1], ij[:, 0]]; out = []; i = 0
        while i < len(q):
            if seen[i]: i += 1; continue
            j = i
            while j + 1 < len(q) and not seen[j + 1]: j += 1
            if j > i and np.hypot(*(q[j] - q[i])) > least or (j - i) * .12 > 2 * least: out.append(p if i == 0 and j == len(q) - 1 else q[i:j+1])
            i = j + 1
        s.add(p); return out

class Page:
    def __init__(s, w=420., h=297.):
        s.w, s.h = w, h; s.items = []; s.texts = []; s.warn = []; n = (int(h * RES) + 1, int(w * RES) + 1); s.map = {k: np.zeros(n, np.uint8) for k in ('obj', 'dim', 'txt', 'no', 'hat')}; s._sum = {}; s.frame = (0, 0, w, h)
    # ------------- drawing
    def _px(s, p): return np.round(np.stack([np.asarray(p)[:, 0], s.h - np.asarray(p)[:, 1]], 1) * RES * 16).astype(np.int32)
    def line(s, p, w=W_DIM, dash=None, grey=0., layer='dim', close=False):
        p = np.asarray(p, float); s.items.append(('line', p, w, dash, grey, close))
        if layer: q = np.concatenate([p, p[:1]]) if close else p; cv2.polylines(s.map[layer], [s._px(q)], False, 1, 1, cv2.LINE_8, 4); s._sum.pop(layer, None)
    def fill(s, rings, grey=0., layer='dim'):
        rings = [np.asarray(r, float) for r in rings]; s.items.append(('fill', rings, grey))
        if layer: cv2.fillPoly(s.map[layer], [s._px(r) for r in rings], 1, cv2.LINE_8, 4); s._sum.pop(layer, None)
    def arc(s, c, r, a0=0, a1=360, **k):
        n = max(8, int(abs(a1 - a0) / 3) + 1); t = np.radians(np.linspace(a0, a1, n)); s.line(np.stack([c[0] + r * np.cos(t), c[1] + r * np.sin(t)], 1), **k)
    def arrow(s, tip, d, L=2.9):
        d = np.asarray(d, float); d = d / np.hypot(*d); n = np.array([-d[1], d[0]]); tip = np.asarray(tip, float); s.fill([[tip, tip - d * L + n * L * .17, tip - d * L - n * L * .17]])
    def dot(s, c, r=.75): t = np.linspace(0, 2 * math.pi, 20); s.fill([np.stack([c[0] + r * np.cos(t), c[1] + r * np.sin(t)], 1)])
    def box_of(s, x, y, w, h, ax, ay, ang):
        """Corner points of a text block of size w x h whose anchor point is at x, y."""
        dx = {'l': 0, 'c': -w / 2, 'r': -w}[ax]; dy = {'b': 0, 'm': -h / 2, 't': -h}[ay]; c, q = math.cos(math.radians(ang)), math.sin(math.radians(ang))
        return np.array([(x + (a + dx) * c - (b + dy) * q, y + (a + dx) * q + (b + dy) * c) for a, b in ((0, 0), (w, 0), (w, h), (0, h))])
    def text(s, x, y, t, size=TXT, ax='l', ay='b', ang=0, bold=False, layer='txt', halo=False, grey=0., check=True):
        """Text on one line; ay='b' puts the foot of the capitals at y. Returns its corner points."""
        if size < SMALL - 1e-9: s.warn.append('letters too small: %r %.1f' % (t, size))
        w = tw(t, size, bold); h = CAP * size; B = s.box_of(x, y, w, h, ax, ay, ang)
        if halo: s.fill([s.box_of(x, y, w + 1.2, h + 1.2, ax, ay, ang) + (np.array([-.6 if ax == 'l' else .6 if ax == 'r' else 0, -.6 if ay == 'b' else .6 if ay == 't' else 0]) @ np.array([[math.cos(math.radians(ang)), math.sin(math.radians(ang))], [-math.sin(math.radians(ang)), math.cos(math.radians(ang))]]))], 1., None)
        u = np.array([math.cos(math.radians(ang)), math.sin(math.radians(ang))]); n = np.array([-u[1], u[0]]); q = np.array(B[0], float)
        for k, part in enumerate(t.split(GS)):
            if k:                                                  # the sign: triangle with a question mark
                e = size * .5; c = q + u * size * .56; s.items.append(('line', np.array([c - u * e - n * size * .1, c + u * e - n * size * .1, c + n * size * .8]), .22, None, 0., True)); z = size * .62; s.items.append(('text', c - u * tw('?', z, True) / 2 + n * size * .02, '?', z, ang, True, 0.)); q = q + u * size * 1.12; s.signs = getattr(s, 'signs', 0) + 1
            if part: s.items.append(('text', q, part, size, ang, bold, grey)); q = q + u * tw(part, size, bold)
        s.texts.append((t, Polygon(B), check))
        if layer: cv2.fillPoly(s.map[layer], [s._px(B)], 1, cv2.LINE_8, 4); s._sum.pop(layer, None)
        return B
    # ------------- free space
    def count(s, layer, B):
        """Number of inked cells of a layer inside the (upright) bounding box of points B."""
        if layer not in s._sum: s._sum[layer] = cv2.integral(s.map[layer])
        I = s._sum[layer]; x0, y0 = B.min(0); x1, y1 = B.max(0); a, b = np.clip([int(x0 * RES), int(x1 * RES) + 1], 0, I.shape[1] - 1); c, d = np.clip([int((s.h - y1) * RES), int((s.h - y0) * RES) + 1], 0, I.shape[0] - 1)
        return int(I[d, b]) - int(I[c, b]) - int(I[d, a]) + int(I[c, a])
    def along(s, layer, p, q):
        n = max(2, int(np.hypot(*(np.subtract(q, p))) * RES)); t = np.linspace(0, 1, n)[:, None]; g = np.asarray(p) * (1 - t) + np.asarray(q) * t; j = np.clip((g[:, 0] * RES).astype(int), 0, s.map[layer].shape[1] - 1); i = np.clip(((s.h - g[:, 1]) * RES).astype(int), 0, s.map[layer].shape[0] - 1); return int((s.map[layer][i, j] > 0).sum())
    def inside(s, B, m=1.): x0, y0, x1, y1 = s.frame; return B[:, 0].min() > x0 + m and B[:, 0].max() < x1 - m and B[:, 1].min() > y0 + m and B[:, 1].max() < y1 - m
    def keep_off(s, x0, y0, x1, y1): cv2.fillPoly(s.map['no'], [s._px(np.array([(x0, y0), (x1, y0), (x1, y1), (x0, y1)]))], 1, cv2.LINE_8, 4); s._sum.pop('no', None)
    def find_spot(s, w, h, anchor, r=0., angs=None, lens=None, home=None, pad=1.1, tail=2.5, radial=True):
        """Best free place for a label w x h with a leader from `anchor` (or from the rim of a circle r around it).
        Returns (start, elbow, end of shelf, text centre)."""
        a = np.asarray(anchor, float); best = None
        for L in lens if lens is not None else (6, 9, 12, 16, 20, 25, 30, 36, 43, 51, 60, 70, 82, 95):
            for g in angs if angs is not None else (45, 135, 225, 315, 30, 60, 120, 150, 210, 240, 300, 330, 20, 70, 110, 160, 200, 250, 290, 340):
                u = np.array([math.cos(math.radians(g)), math.sin(math.radians(g))]); st = a + u * r; el = st + u * L; sx = 1 if u[0] >= 0 else -1; sh = el + [sx * tail, 0]; c = sh + [sx * (w / 2 + .8), 0]
                B = s.box_of(c[0], c[1], w + 2 * pad, h + 2 * pad, 'c', 'm', 0)
                if not s.inside(B): continue
                hard = s.count('txt', B) + s.count('no', B); obj = s.count('obj', B); dim = s.count('dim', B)
                cost = L * .05 + 6 * (s.count('hat', B) > 0) + 40 * (hard > 0) + 14 * (obj > 0) + 14 * (dim > 0) + .004 * (hard + obj + dim) + .03 * s.along('obj', st + u, el) + 3. * (s.along('txt', st + u, sh) > 0) + .1 * s.along('dim', st + u, sh) + 1.5 * (s.along('no', st, sh) > 0)
                if home is not None and home[0] < c[0] < home[2] and home[1] < c[1] < home[3]: cost += 1.2
                if best is None or cost < best[0]: best = (cost, st, el, sh, c)
            if best and best[0] < 1.2 + L * .05: break
        return best
    # ------------- hatching
    def hatch(s, poly, ang=45, gap=2., w=W_HAT, layer=None, cross=False):
        """Hatches a shapely polygon; slivers are filled black, as usual for thin sheets."""
        poly = poly.simplify(.002).buffer(0)                      # corner points that lie on top of each other upset the clipping
        for g in getattr(poly, 'geoms', [poly]):
            if g.is_empty or g.geom_type != 'Polygon' or g.area < .02: continue
            cv2.fillPoly(s.map['hat'], [s._px(np.array(r.coords)) for r in (g.exterior, *g.interiors)], 1, cv2.LINE_8, 4); s._sum.pop('hat', None)
            if 2 * g.area / g.length < .33: s.fill([np.array(g.exterior.coords)] + [np.array(i.coords) for i in g.interiors], 0., layer); continue
            for a in ((ang, ang + 90) if cross else (ang,)):
                r = affinity.rotate(g, -a, origin=(0, 0)); r = r if r.is_valid else r.buffer(0); x0, y0, x1, y1 = r.bounds; ys = np.arange(math.ceil(y0 / gap) * gap, y1, gap)
                if not len(ys): continue
                L = MultiLineString([[(x0 - 1, y), (x1 + 1, y)] for y in ys]).intersection(r)
                for q in getattr(L, 'geoms', [L]):
                    if q.geom_type == 'LineString' and q.length > .15: s.line(np.array(affinity.rotate(q, a, origin=(0, 0)).coords), w, layer=layer)
    # ------------- tables
    def table(s, x, y, head, rows, size=SMALL, align=None, row=None, widths=None, title=None):
        """Table with its top left corner at x, y. Returns (width, height)."""
        n = len(head); row = row or size * 1.45; align = align or 'l' * n; head = [str(h).split('\n') for h in head]; rows = [[str(c) for c in r] for r in rows]; hh = row * max(len(h) for h in head) + .8
        W = widths or [max([tw(p, size, True) for p in head[i]] + [tw(r[i], size) for r in rows]) + 3. for i in range(n)]; X = np.concatenate([[0], np.cumsum(W)]) + x; top = y
        if title: s.text(x, y - CAP * TXT, title, TXT, bold=True); y -= CAP * TXT + 2.
        s.fill([[(X[0], y), (X[-1], y), (X[-1], y - hh), (X[0], y - hh)]], .88, None)
        for i in range(n):
            for k, p in enumerate(head[i]): s.text(X[i] + 1.5, y - .4 - row * k - row / 2, p, size, 'l', 'm', bold=True)
        y1 = y - hh
        for r in rows:
            for i in range(n): s.text({'l': X[i] + 1.5, 'r': X[i+1] - 1.5, 'c': (X[i] + X[i+1]) / 2}[align[i]], y1 - row / 2, r[i], size, align[i], 'm')
            y1 -= row; s.line([(X[0], y1), (X[-1], y1)], .1, grey=.45, layer=None)
        for q in X: s.line([(q, y), (q, y1)], W_DIM, layer=None)
        for q in (y, y - hh, y1): s.line([(X[0], q), (X[-1], q)], W_THIN, layer=None)
        s.keep_off(X[0], y1, X[-1], top); return X[-1] - X[0], top - y1
    def para(s, x, y, lines, size=SMALL, gap=1.5, title=None):
        """Block of text lines, top left corner at x, y. Returns its height."""
        y0 = y
        if title: s.text(x, y - CAP * TXT, title, TXT, bold=True); y -= CAP * TXT + 2.6
        for l in lines: s.text(x, y - CAP * size, l, size); y -= size * gap
        return y0 - y
    # ------------- check and output
    def check(s):
        """Text that touches other text, a drawn edge, or the page border."""
        out = list(s.warn)
        for i, (t, P, c) in enumerate(s.texts):
            if not c: continue
            B = np.array(P.exterior.coords)
            if not s.inside(B, 0): out.append('text outside the frame: %r' % t)
            for t2, P2, c2 in s.texts[i+1:]:
                if c2 and P.buffer(.25).intersects(P2): out.append('text on text: %r / %r' % (t, t2))
            if s.obj_hits(P): out.append('text on an edge: %r' % t)
        return out
    def obj_hits(s, P):
        m = np.zeros_like(s.map['obj']); B = np.array(P.exterior.coords); x0, y0, x1, y1 = P.bounds; a, b = int(x0 * RES), int(x1 * RES) + 2; c, d = int((s.h - y1) * RES), int((s.h - y0) * RES) + 2
        if a < 0 or c < 0: return False
        cv2.fillPoly(m, [s._px(B)], 1, cv2.LINE_8, 4); return bool((m[c:d, a:b] & s.map['obj'][c:d, a:b]).sum() > 2)
    def save(s, pdf, png=None, dpi=130, title='', true_size=False):
        K = 72 / 25.4 / F; doc = pymupdf.open(); pg = doc.new_page(width=s.w * K, height=s.h * K); q = lambda p: pymupdf.Point(float(p[0]) * K, (s.h - float(p[1])) * K); wr = {}
        S = pg.new_shape(); words = []; style = None; FO = [pymupdf.Font(fontfile=f) for f, _ in FONTS]
        def end(st):
            if st is None: return
            if st[0] == 'line': S.finish(width=st[1] * K, color=(st[3],) * 3, dashes=None if not st[2] else '[' + ' '.join('%.3f' % (d * K) for d in st[2]) + '] 0', lineCap=1 if not st[2] else 0, lineJoin=1, closePath=st[4])
            else: S.finish(width=0, color=None, fill=(st[1],) * 3, even_odd=True)
        for it in s.items:
            if it[0] == 'text': words.append(it); continue
            st = ('line', it[2], it[3], it[4], it[5]) if it[0] == 'line' else ('fill', it[2])
            if st != style or it[0] == 'fill': end(style); style = st
            if it[0] == 'line': S.draw_polyline([q(p) for p in (np.concatenate([it[1], it[1][:1]]) if it[5] else it[1])])        # each closed line gets its own last side; closePath alone closes only the last of a group
            else:
                for r in it[1]: S.draw_polyline([q(p) for p in np.concatenate([r, r[:1]])])
        end(style); S.commit()
        for _, p, t, size, ang, bold, grey in words:               # upright text goes into one block per shade, turned text is written one by one
            if ang: T = pymupdf.TextWriter(pg.rect); T.append(q(p), t, font=FO[bold], fontsize=size * K); T.write_text(pg, color=(grey,) * 3, morph=(q(p), pymupdf.Matrix(ang))); continue
            wr.setdefault(grey, pymupdf.TextWriter(pg.rect)).append(q(p), t, font=FO[bold], fontsize=size * K)
        for grey, T in wr.items(): T.write_text(pg, color=(grey,) * 3)
        doc.set_metadata(dict(title=title, creator='Desk Buddy blueprint tool'))
        if true_size: doc.xref_set_key(doc.pdf_catalog(), 'ViewerPreferences', '<</PrintScaling/None/PickTrayByPDFSize true>>')
        try: doc.subset_fonts()
        except Exception as e: print('    fonts not subset:', e)
        doc.save(pdf, garbage=4, deflate=True); doc.close()
        if png: d = pymupdf.open(pdf); d[0].get_pixmap(dpi=dpi, colorspace=pymupdf.csGRAY).save(png); d.close()

# ------------------------------------------------------------------ frame and title block
def third_angle(P, x, y, r=3.1):
    """Third angle projection sign: circles on the left, cone on the right of them seen from the side."""
    for q in (r, r * .5): P.arc((x, y), q, w=W_THIN, layer=None)
    P.line([(x - r - 1.2, y), (x + r + 1.2, y)], .13, (2, .6, .5, .6), layer=None); P.line([(x, y - r - 1.2), (x, y + r + 1.2)], .13, (2, .6, .5, .6), layer=None)
    a = x + r + 3.2; P.line([(a, y - r * .5), (a + 2.2 * r, y - r), (a + 2.2 * r, y + r), (a, y + r * .5)], W_THIN, close=True, layer=None); P.line([(a - 1.2, y), (a + 2.2 * r + 1.2, y)], .13, (2, .6, .5, .6), layer=None)

def frame(P, info, n, N, scale_text, part=None, title=''):
    """Border with grid letters and the title block. info: project, date, rev, status, tol. The strip above the block is kept free for guess_strip."""
    m = 10.; x0, y0, x1, y1 = m, m, P.w - m, P.h - m; P.frame = (x0, y0, x1, y1); P.line([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], .7, close=True, layer=None); P.line([(m-5, m-5), (P.w-m+5, m-5), (P.w-m+5, P.h-m+5), (m-5, P.h-m+5)], .18, close=True, layer=None)
    for i in range(8):
        a, b = x0 + (x1 - x0) * i / 8, x0 + (x1 - x0) * (i + 1) / 8
        for y in (m - 2.5, P.h - m + 2.5): P.text((a + b) / 2, y, str(i + 1), SMALL, 'c', 'm', layer=None, check=False)
        if i:
            for y in (m, P.h - m): P.line([(a, y), (a, y + (-5 if y < 50 else 5))], .18, layer=None)
    for i in range(6):
        a, b = y1 - (y1 - y0) * i / 6, y1 - (y1 - y0) * (i + 1) / 6
        for x in (m - 2.5, P.w - m + 2.5): P.text(x, (a + b) / 2, 'ABCDEF'[i], SMALL, 'c', 'm', layer=None, check=False)
        if i:
            for x in (m, P.w - m): P.line([(x, a), (x + (-5 if x < 50 else 5), a)], .18, layer=None)
    W, H = BLOCK; bx, by = x1 - W, y0; P.fill([[(bx, by), (x1, by), (x1, by + H), (bx, by + H)]], 1., None)
    P.line([(bx, by), (x1, by), (x1, by + H), (bx, by + H)], .6, close=True, layer=None)
    def cell(x, y, w, h, label, val, size=TXT, bold=False):
        P.line([(bx + x, by + y), (bx + x + w, by + y), (bx + x + w, by + y + h), (bx + x, by + y + h)], .18, close=True, layer=None)
        P.text(bx + x + 1.6, by + y + h - 1.3, label, SMALL, 'l', 't', grey=.35, check=False)
        if val:
            while tw(val, size, bold) > w - 3 and size > SMALL: size = max(SMALL, size - .1)
            if tw(val, size, bold) > w - 2: P.warn.append('title block text too long: %r' % val)
            P.text(bx + x + 1.6, by + y + 1.7, val, size, 'l', 'b', bold=bold, check=False)
    p = part or {}
    cell(0, 31, 48, 12, 'Project', info['project'], 6., True); cell(48, 31, 118, 12, 'Sheet', title, 6., True); cell(166, 31, 34, 12, 'Number', '%d of %d' % (n, N), 6., True)
    if part: cell(0, 20.5, 48, 10.5, 'Print file', p['file'], TXT + .5, True); cell(48, 20.5, 82, 10.5, 'Material and colour', p['material_text']); cell(130, 20.5, 26, 10.5, 'Pieces', str(p['copies'])); cell(156, 20.5, 44, 10.5, 'Weight of one', '%s g' % p['grams'])
    else: cell(0, 20.5, 200, 10.5, 'Part', info.get('all', 'the whole robot'))
    cell(0, 10, 48, 10.5, 'Scale (on A4)', scale_text, TXT, True); cell(48, 10, 30, 10.5, 'Units', 'mm'); cell(78, 10, 40, 10.5, 'Date', info['date']); cell(118, 10, 30, 10.5, 'Revision', info['rev']); cell(148, 10, 52, 10.5, 'Third angle', None); third_angle(P, bx + 178.5, by + 15.2)
    cell(0, 0, 118, 10, 'General tolerance', info['tol']); cell(118, 0, 82, 10, 'Status', info['status'], TXT, True)
    P.keep_off(bx - 1, by, x1, by + H + STRIP + 1); return bx, by + H
BLOCK, STRIP = (200., 43.), 8.

def guess_strip(P, text):
    """Explains the sign for assumed sizes, right above the title block."""
    x1 = P.w - 10.; bx = x1 - BLOCK[0]; y = 10. + BLOCK[1]; P.line([(bx, y), (x1, y), (x1, y + STRIP), (bx, y + STRIP)], .6, close=True, layer=None); P.text(bx + 1.6, y + STRIP / 2, GS + '  ' + text, SMALL, 'l', 'm', check=False)
    if tw(GS + '  ' + text, SMALL) > BLOCK[0] - 3: P.warn.append('explanation of the sign is too long')

def scale_bar(P, x, y, scale, text=True):
    """A ruler in model millimetres that stays right when the sheet is printed smaller."""
    L = 100 if scale <= .6 else 50 if scale <= 1 else 20 if scale < 2.5 else 10 if scale < 6 else 5; n = 5 if L != 20 else 4; q = L / n * scale
    for i in range(n): P.fill([[(x + i * q, y), (x + (i + 1) * q, y), (x + (i + 1) * q, y + 1.6), (x + i * q, y + 1.6)]], 0. if i % 2 == 0 else 1., None)
    P.line([(x, y), (x + L * scale, y), (x + L * scale, y + 1.6), (x, y + 1.6)], W_DIM, close=True, layer=None)
    for i in range(n + 1): P.text(x + i * q, y + 2.6, '%g' % (L / n * i), SMALL, 'c', 'b')
    P.text(x + L * scale + 4, y, 'mm, at the main scale', SMALL)
    P.keep_off(x - 2, y - 2, x + L * scale + 42, y + 7)

