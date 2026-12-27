"""Desk Buddy blueprint tool: engineering drawing sheets (vector PDF + check PNG) from the assembly STEP and the STL print files.

  python blueprints.py SHEETS.py parts                    names, counts and sizes of everything in the STEP
  python blueprints.py SHEETS.py inspect "Base body" z    holes, round faces and flat faces of a part, to write picks for
  python blueprints.py SHEETS.py build [id ...]           makes the sheets (all, or the ones named); --budget 50 stops after about
                                                          50 s with exit code 3: run the same command again, finished views are kept
  python blueprints.py SHEETS.py merge OUT.pdf            joins the finished sheets into one PDF

SHEETS.py is the data file: STEP, PRINT_DIR, INFO, GROUPS, MOTIONS, PARTS, SHEETS (see sheets_round.py).
Every number on a dimension is measured from the picked geometry; the data file only says what to pick and where the number goes.
Picks (bp_cad.py): ext('+x') outermost place; cir(part,(x,y,z),d=4) full circle; arc() corner; cyl() round face; pln(part,(x,y,z),'+z')
flat face; edg() edge; vtx() corner; hit(part,start,dir,k) k-th place where a ray meets the surface; quad(), mid(), off().
A coordinate may be None = any. `d` only helps to find the right circle, it is never printed."""
import sys, os, math, json, time, importlib.util
import numpy as np
from bp_cad import *
from bp_cad import Geo, Pick
import bp_cad, bp_draw as B
from bp_draw import Page, TXT, SMALL, F, GS, tw, CAP, link, Cover, Polygon, LineString, Point, unary_union, cv2

LOOK = {'front': ('-y', '+z'), 'back': ('+y', '+z'), 'left': ('-x', '+z'), 'right': ('+x', '+z'), 'top': ('+z', '+y'), 'bottom': ('-z', '-y'),     # third angle: every view lies on the side it is seen from
        'iso': ((.62, -1, .62), '+z'), 'iso-left': ((-.62, -1, .62), '+z'), 'iso-back': ((-.62, 1, .62), '+z'), 'iso-below': ((.62, -1, -.62), '+z')}
def num(v, places=2):
    """One place when that is right to 0.025 mm, else two; no trailing zeros."""
    v = float(v); s = '%.1f' % v if abs(v - round(v, 1)) < .026 else '%.*f' % (places, v); return s.rstrip('0').rstrip('.') if '.' in s else s

# ---------------------------------------------------------------- what a sheet file is written with
class Item:
    def __init__(s, kind, **k): s.kind = kind; s.__dict__.update(k)
def hor(a, b, side='bottom', t='{}', gap=0, row=None): return Item('lin', a=a, b=b, side=side, t=t, gap=gap, row=row)              # horizontal size, side 'top' or 'bottom'
def ver(a, b, side='left', t='{}', gap=0, row=None): return Item('lin', a=a, b=b, side=side, t=t, gap=gap, row=row)                # vertical size, side 'left' or 'right'
def across(c, side='top', t='Ø{}', gap=0, row=None): return Item('lin', a=c, b=None, side=side, t=t, gap=gap, row=row)             # diameter of a round face seen from the side
def ali(a, b, out=0, t='{}', angs=None): return Item('ali', a=a, b=b, out=out, t=t, angs=angs)                                     # along the line from a to b; also wall thickness
def wall(part, start, dir, t='{}', k=0, angs=None): return Item('ali', a=hit(part, start, dir, k), b=hit(part, start, dir, k + 1), out=0, t=t, angs=angs)
def dia(c, t='Ø{}', count=False, ang=None, out=None): return Item('dia', a=c, t=t, count=count, ang=ang, out=out)                  # diameter with a leader; count=True adds "4×" by counting equal holes
def rad(c, t='R{}', ang=None, out=None): return Item('rad', a=c, t=t, ang=ang, out=out, count=False)
def ang(a, b, r=16, t='{}°'): return Item('ang', a=a, b=b, r=r, t=t)                                                               # angle between two edges or flat faces seen edge-on
def note(a, text, vals=(), ang=None, out=None, dot=False): return Item('note', a=a, text=text, vals=vals, ang=ang, out=out, dot=dot)       # leader note; vals fill the {}: (pick, pick) distance, (pick, pick, '+x') distance in a direction, pick = its diameter, ('r', pick) = its radius
def cline(a, more=3): return Item('cline', a=a, more=more)                                                                         # centre line of a round face
def cmark(*c): return Item('cmark', c=c)                                                                                           # centre cross
def pcd(centre, hole, t='Ø{}', ang=None): return Item('pcd', a=centre, b=hole, t=t, ang=ang)                                       # circle through hole centres
def swing(motion, r=30, zero='-y', words=('{}°', '{}°')): return Item('swing', m=motion, r=r, zero=zero, words=words)              # turning range from MOTIONS
def view(name, look, at, parts=None, **k): return Item('view', name=name, look=look, at=at, parts=parts, **k)
def detail(name, of, centre, r, scale, at, **k): return Item('view', name=name, of=of, centre=centre, r=r, scale=scale, at=at, look=None, parts=None, **k)
def hole_table(view, at, title='Holes', max_rows=40): return Item('holes', view=view, at=at, title=title, max_rows=max_rows)
def parts_table(at, items=None, title='Parts', split=60, columns=('no', 'label', 'qty', 'made', 'file'), start=0): return Item('parts', at=at, items=items, title=title, split=split, columns=columns, start=start)
def table(at, head, rows, title=None, align=None): return Item('table', at=at, head=head, rows=rows, title=title, align=align)
def words(at, lines, title=None, size=SMALL): return Item('words', at=at, lines=lines, title=title, size=size)
def shape(at, w, h, r, check=None): return Item('shape', at=at, w=w, h=h, r=r, check=check)                                          # true-size rounded rectangle; check = (width pair, height pair, corner pick) compares it with the model
def screw_table(at, letters, title='Screws'): return Item('screwtable', at=at, letters=letters, title=title)                              # the rows of SCREWS with these letters, counted and measured in the STEP
def screw_totals(at): return Item('screwtotals', at=at)
def print_facts(at, part): return Item('facts', at=at, part=part)

# ---------------------------------------------------------------- a view placed on paper
class PV:
    def __init__(s, sh, it):
        s.sh, s.it, s.m, s.P = sh, it, sh.m, sh.page; g = it.__dict__.get; s.name = it.name; s.scale = g('scale') * F if g('scale') else sh.scale; s.parent = None      # scale: as printed on A4; s.scale: on the 420 x 297 layout
        if g('of'):
            q = s.parent = sh.views[it.of]
            for k in 'ids pose shift turn d up right cut'.split(): setattr(s, k, getattr(q, k))
            s.raw = q.raw; s.c2 = s.flat(it.centre.get(s.m, q).p); s.r = it.r; lo = s.c2 - it.r; hi = s.c2 + it.r
        else:
            d, up = LOOK[it.look] if isinstance(it.look, str) else it.look; s.d = vec(d); s.up = vec(up); s.up = unit(s.up - s.d * (s.up @ s.d)); s.right = np.cross(s.up, s.d); s.pose, s.shift, s.turn = g('pose'), g('shift'), None
            want = it.parts if it.parts is not None else sh.spec.get('part') or [i.id for i in s.m.home]
            if isinstance(want, list): want = [z for p in want for z in ([h['id'] for h in sh.bk.screws() if h['letter'] in p[7:]] if p.startswith('screws:') else [p])]
            s.ids = s.m.ids(want, g('hide') or ())
            if g('as_printed'): r = sh.print_match(s.ids[0]); s.turn = r['M']; assert s.turn is not None, 'the print file does not match ' + s.ids[0]
            s.cut = None; c = g('cut')
            if isinstance(c, str): ax, v = c.split('='); s.cut = float(v) * float(s.d @ DIRS['+' + ax.strip()])
            elif c is not None: s.cut = float(c.get(s.m, s).p @ s.d)
            s.whole = s.m.ids(it.whole) if g('whole') else []
            s.raw = s.m.view(s.ids, s.d, s.up, s.pose, s.shift, s.cut, s.whole, bool(g('hidden')), bool(g('smooth')), s.turn); s.r = None
            Q = np.concatenate([p for r in s.raw['lines'].values() for k in ('v', 'o', 'f') for p in r[k]]); lo, hi = Q.min(0), Q.max(0)
            if g('clip'): s.c2 = s.flat(it.clip[0].get(s.m, s).p); s.r = it.clip[1]; lo = s.c2 - s.r; hi = s.c2 + s.r
        a = it.at; mid = (lo + hi) / 2; o = [0, 0]
        for i in (0, 1):                                          # a view name instead of a number lines the view up with that view
            if isinstance(a[i], str): q = sh.views[a[i]]; e = (s.right, s.up)[i]; f = (q.right, q.up)[i]; assert abs(e @ f) > .999 and q.scale == s.scale, 'cannot line up %s with %s' % (s.name, a[i]); o[i] = q.o[i]
            else: o[i] = a[i] - mid[i] * s.scale
        s.o = np.array(o, float); s.lo, s.hi = lo * s.scale + s.o, hi * s.scale + s.o; s.tops = []
    def flat(s, p): p = np.asarray(p, float); return np.stack([p @ s.right, p @ s.up], -1)
    def on(s, p): return s.flat(p) * s.scale + s.o                 # model point -> paper
    def pap(s, q): return np.asarray(q) * s.scale + s.o            # flat view point -> paper
    def draw(s):
        P = s.P; g = s.it.__dict__.get; clip = Point(*s.pap(s.c2)).buffer(s.r * s.scale, 64) if s.r else None; many = len(s.ids) > 24; W = g('w') or (.25 if many and not s.r else .35 if s.scale < .9 else B.W_OBJ); WC = g('wcut') or (.42 if many and not s.r else .45 if s.scale < .9 else B.W_CUT)
        def put(L, w, dash=None, grey=0., layer='obj'):
            for p in L:
                if clip is None: P.line(p, w, dash, grey, layer); continue
                q = LineString(p).intersection(clip)
                for e in getattr(q, 'geoms', [q]):
                    if e.geom_type == 'LineString' and e.length > .05: P.line(np.array(e.coords), w, dash, grey, layer)
        polys = s.caps(clip)
        for id, poly in polys: h = s.sh.style(id); P.hatch(poly, h.get('angle', 45), h.get('gap', 2.), cross=h.get('cross', False))
        cov = Cover(*(s.lo - 2), *(s.hi + 2)) if s.r is None else Cover(*(s.pap(s.c2 - s.r) - 2), *(s.pap(s.c2 + s.r) + 2)); vis = {}
        for id, r in s.raw['lines'].items(): vis[id] = link([s.pap(p) for k in ('v', 'o', 'f') for p in r[k]])
        if s.r:
            keep = lambda p: p[:, 0].max() > cov.o[0] and p[:, 1].max() > cov.o[1] and p[:, 0].min() < 2 * s.on_c()[0] - cov.o[0] and p[:, 1].min() < 2 * s.on_c()[1] - cov.o[1]; vis = {k: [p for p in L if keep(p)] for k, L in vis.items()}
        for L in vis.values():
            for p in L: cov.add(p)
        for key, w, dash, grey in (('h', B.W_THIN, B.HID, .2), ('oh', B.W_THIN, B.HID, .2), ('s', .13, None, .55)):
            for r in s.raw['lines'].values():
                if r.get(key):
                    L = [s.pap(p) for p in r[key]]; L = [p for p in L if not s.r or keep(p)]
                    for p in link(L): put(cov.new(p), w, dash, grey, 'obj' if key != 's' else 'hat')
        for L in vis.values(): put(L, W)
        for id, poly in polys:
            for e in getattr(poly, 'geoms', [poly]):
                if e.geom_type == 'Polygon':
                    for r in [e.exterior, *e.interiors]:
                        if clip is None: P.line(np.array(r.coords), WC, layer='obj')
                        else: put([np.array(r.coords)], WC)
        for ph in g('phantom') or []:
            o = s.m.outline(s.m.ids(ph['parts']), ph['pose'], s.d, s.up)
            for r in o: q = s.pap(r); P.line(q, B.W_THIN, B.PHA, .25, layer='dim'); s.lo = np.minimum(s.lo, q.min(0)); s.hi = np.maximum(s.hi, q.max(0))
        if s.r: c = s.on_c(); P.arc(c, s.r * s.scale, w=B.W_THIN, layer='dim'); s.lo, s.hi = c - s.r * s.scale, c + s.r * s.scale
        if g('centres', None) if 'centres' in s.it.__dict__ else (len(s.ids) == 1 and not s.r and s.turn is None and not isinstance(s.it.look, tuple) and 'iso' not in s.it.look):
            for h in s.sh.holes(s.ids[0], s.d, s.cut):
                if h['through'] or (h['open_up'] if s.d.sum() > 0 else h['open_dn']): s.cross(s.on(h['c']), h['d'] / 2 * s.scale)
        if g('as_printed'):                                        # outline of the print bed under the part
            z = min(i.bbox[0][2] for i in [s.m.byid[s.ids[0]].moved(s.turn)]); b = s.m.byid[s.ids[0]].moved(s.turn).bbox; e = 8; q = np.array([(b[0][0]-e, b[0][1]-e, z), (b[1][0]+e, b[0][1]-e, z), (b[1][0]+e, b[1][1]+e, z), (b[0][0]-e, b[1][1]+e, z)]); q = s.on(q); s.lo = np.minimum(s.lo, q.min(0)); s.hi = np.maximum(s.hi, q.max(0))
            ob = unary_union([Polygon(s.pap(r)) for r in s.m.outline(s.ids, None, s.d, s.up, s.turn)]).buffer(.4); L = LineString(np.concatenate([q, q[:1]])).difference(ob)
            for e in getattr(L, 'geoms', [L]): P.line(np.array(e.coords), B.W_THIN, grey=.3, layer='obj')
        s.vlo, s.vhi = s.lo.copy(), s.hi.copy()
    def on_c(s): return s.pap(s.c2)
    def caps(s, clip=None):
        """Cut faces as paper polygons; where two parts overlap (a screw in plastic) the smaller one wins."""
        if hasattr(s, '_caps') and clip is None: return s._caps
        L = []
        for id, C in s.raw['caps'].items():
            A = [Polygon(s.pap(o), [s.pap(h) for h in H]).buffer(0) for o, H in C if len(o) > 2]
            if A: L.append((id, unary_union(A)))
        L.sort(key=lambda t: t[1].area); out = []; done = None
        front = [i for i in (s.parent or s).whole if s.m.posed([i], s.pose, s.shift)[0].rough.dot(np.abs(s.d)).max() > s.cut + .01] if s.cut is not None and getattr(s.parent or s, 'whole', None) else []
        front = [i for i in front if i in s.raw['map']['ids']]
        if front: done = unary_union([Polygon(s.pap(r)).buffer(0) for i in front for r in s.m.outline([i], s.pose, s.d, s.up)])
        for id, q in L:
            if done is not None: q2 = q.difference(done)
            else: q2 = q
            done = q if done is None else done.union(q)
            if clip is not None: q2 = q2.intersection(clip)
            if not q2.is_empty: out.append((id, q2))
        s._caps = out; return out
    def cross(s, c, r):
        e = r + 1.6; dash = None if r < 6 else B.CEN
        for v in ((1, 0), (0, 1)): v = np.array(v, float); s.P.line([c - v * e, c + v * e], B.W_DIM, dash, layer='dim')
    # ------------------------------------------------------------ dimensions
    def geo(s, a):
        g = a.get(s.m, s)
        if s.r and np.hypot(*(s.flat(g.p) - s.c2)) > s.r and not (np.hypot(*(s.flat(g.pts) - s.c2).T) < s.r).any(): s.P.warn.append('%s: %r lies outside the circle of the detail' % (s.name, a))
        return g
    def log(s, it, val, text): s.sh.log.append(dict(view=s.name, kind=it.kind, value=round(float(val), 4), text=text, picks=[repr(getattr(it, k)) for k in ('a', 'b') if getattr(it, k, None) is not None]))
    def linear(s):
        P = s.P; todo = {k: [] for k in ('top', 'bottom', 'left', 'right')}
        for it in s.it.__dict__.get('dims') or []:
            if it.kind != 'lin': continue
            try: s.geo(it.a); it.b is None or s.geo(it.b)
            except LookupError as e: P.warn.append('SIZE LEFT OUT in %s: %s' % (s.name, e)); continue
            u = np.array([1., 0]) if it.side in ('top', 'bottom') else np.array([0., 1]); U = s.right if u[0] else s.up; a = s.geo(it.a)
            if it.b is None: q = a.p; a, b = Geo(q - U * a.r, r=a.r), Geo(q + U * a.r, r=a.r)
            else: b = s.geo(it.b)
            for g in (a, b):
                if g.n is not None and abs(g.n @ U) < .9995: P.warn.append('%s: %r is not square to the measured direction' % (s.name, it.a))
            if a.p @ U > b.p @ U: a, b = b, a
            val = (b.p - a.p) @ U; t = it.t.format(s.sh.num(val)); s.log(it, val, t); A, Z = s.on(a.p) @ u, s.on(b.p) @ u; w = tw(t, TXT); span = Z - A
            mode = 0 if span >= w + 8 else 1 if span >= w + 1.2 else 2; lo, hi = (A, Z) if mode == 0 else (A - 7, Z + 7) if mode == 1 else (A - 7, Z + 4.4 + w + 1)
            todo[it.side].append(dict(it=it, a=a, b=b, A=A, Z=Z, t=t, w=w, mode=mode, lo=lo, hi=hi, u=u))
        for side, L in todo.items():
            if not L: continue
            i = 1 if side in ('top', 'bottom') else 0; sg = 1 if side in ('top', 'right') else -1; edge = (s.hi if sg > 0 else s.lo)[i]; rows = {}; done = []
            for d in sorted(L, key=lambda d: (d['it'].row is None, d['Z'] - d['A'])):
                r = d['it'].row or 0
                if d['it'].row is None:
                    while any(d['lo'] < h - .01 and l + .01 < d['hi'] for l, h in rows.get(r, [])): r += 1
                    # a longer size never goes inside a shorter one that it spans
                    r = max([r] + [q + 1 for q, z in rows.items() for l, h in z if d['A'] <= l + .01 and h - .01 <= d['Z'] and h - l < d['Z'] - d['A'] - .01])
                rows.setdefault(r, []).append((d['lo'], d['hi'])); c = edge + sg * (8.5 + 7.6 * r + d['it'].gap); d['c'] = c; done.append(d)
            for d in done:
                c, u = d['c'], d['u']; pos = lambda t, e: np.array([t, e]) if i else np.array([e, t])
                for g, T in ((d['a'], d['A']), (d['b'], d['Z'])):
                    Q = s.on(g.pts); Q = Q[np.abs(Q @ u - T) < .03 * max(1, s.scale)]; e = Q[:, i] if len(Q) else np.array([s.on(g.p)[i]]); f = e[np.argmin(np.abs(e - c))]
                    if s.r: f = np.clip(f, s.lo[i], s.hi[i])
                    v = np.sign(c - f) or 1
                    if abs(c - f) > 1.5: P.line([pos(T, f + v), pos(T, c + v * 1.8)])
                a, z = pos(d['A'], c), pos(d['Z'], c)
                if d['mode'] == 0: P.line([a, z]); P.arrow(a, -u); P.arrow(z, u)
                else: P.line([a - u * 6.5, z + u * (6.5 if d['mode'] == 1 else 4.4 + d['w'])]); P.arrow(a, u); P.arrow(z, -u)
                s.lo[i] = min(s.lo[i], c - 1.8 - (5 if side == 'left' else 0)); s.hi[i] = max(s.hi[i], c + 1.8 + (4 if side == 'top' else 0)); s.lo[1-i] = min(s.lo[1-i], d['lo']); s.hi[1-i] = max(s.hi[1-i], d['hi'])
            for d in done:                                        # numbers last, moved along the line if something crosses them
                c, u = d['c'], d['u']; w = d['w']
                if d['mode'] == 2: C = [d['Z'] + 4 + w / 2]
                else: m = (d['A'] + d['Z']) / 2; e = (d['Z'] - d['A'] - w) / 2 - (3.6 if d['mode'] == 0 else .4); C = [m] + [m + q * f for f in np.arange(2, max(e, 0), 2) for q in (1, -1)]
                best = None
                for q in C:
                    x, y, g = (q, c + 1., 0) if i else (c - 1., q, 90); BX = P.box_of(x, y, w + 1, CAP * TXT, 'c', 'b', g); k = P.count('dim', BX) + 3 * P.count('obj', BX) + 5 * P.count('txt', BX)
                    if best is None or k < best[0]: best = (k, x, y, g)
                    if not k: break
                P.text(best[1], best[2], d['t'], TXT, 'c', 'b', best[3], halo=best[0] > 0)
    def leader(s, a, r, text, it, angs=None, dot=False, c=None):
        """Text with a leader line; picks a free spot unless it.ang / it.out say where."""
        P = s.P; L = text.split('\n'); w = max(tw(q, TXT) for q in L); h = CAP * TXT + (len(L) - 1) * TXT * 1.35; k = {}
        if it.ang is not None: k['angs'] = (it.ang,)
        elif angs is not None: k['angs'] = angs
        if it.out is not None: k['lens'] = (it.out,)
        b = P.find_spot(w, h, a, r, home=(*s.vlo, *s.vhi), **k)
        if b is None: P.warn.append('no room for %r' % text); return
        if b[0] > 12: P.warn.append('tight spot for %r in %s' % (text, s.name))
        _, st, el, sh, q = b; P.line([st, el, sh]); s.lo = np.minimum(s.lo, q - [w / 2, h / 2]); s.hi = np.maximum(s.hi, q + [w / 2, h / 2])
        s.sh.ends.append((s, st, 'note'))
        if dot: P.dot(st)
        else: P.arrow(st, st - el)
        over = P.count('hat', P.box_of(*q, w + 1, h + 1, 'c', 'm', 0)) > 0
        for i, t in enumerate(L): P.text(q[0] - w / 2 if sh[0] >= el[0] else q[0] + w / 2, q[1] + h / 2 - CAP * TXT - i * TXT * 1.35, t, TXT, 'l' if sh[0] >= el[0] else 'r', halo=over)
    def others(s, only=None):
        P = s.P
        for it in s.it.__dict__.get('dims') or []:
            if it.kind == 'lin' or (only is not None) != (it.kind in ('cline', 'cmark', 'pcd', 'swing', 'ang')): continue
            try: s.one(it)
            except LookupError as e: P.warn.append('SIZE LEFT OUT in %s: %s' % (s.name, e))
    def one(s, it):
            P = s.P
            if it.kind in ('dia', 'rad'):
                g = s.geo(it.a); c = s.on(g.p); face = abs(g.ax @ s.d) > .999; val = g.r * (2 if it.kind == 'dia' else 1); t = it.t.format(s.sh.num(val))
                if not face: P.warn.append('%s: %r is not seen face-on, use across()' % (s.name, it.a))
                if it.count: n = s.sh.count_circles(it.a.part or s.ids, g, s.d); t = ('%d× ' % n if n > 1 else '') + t
                A = None
                if it.kind == 'rad' or getattr(g, 'span', 7) < 6.2: q = s.on(g.pts) - c; A = np.degrees(np.arctan2(q[:, 1], q[:, 0])); A = [A[len(A) // 2], *A[1:-1]]
                s.log(it, val, t); s.leader(c, g.r * s.scale, t, it, A)
            elif it.kind == 'note':
                v = []
                for q in it.vals:
                    if isinstance(q, tuple) and q[0] == 'r': v.append(s.geo(q[1]).r)
                    elif isinstance(q, tuple): a, b = s.geo(q[0]), s.geo(q[1]); v.append(np.linalg.norm(b.p - a.p) if len(q) < 3 else abs((b.p - a.p) @ vec(q[2])))
                    else: v.append(2 * s.geo(q).r)
                t = it.text.format(*[s.sh.num(x) for x in v]); [s.log(it, x, t) for x in v]; g = s.geo(it.a); s.leader(s.on(g.p), 0, t, it, dot=it.dot)
            elif it.kind == 'ali': s.aligned(it)
            elif it.kind == 'cline': g = s.geo(it.a); a, b = s.on(g.a), s.on(g.b); u = (b - a) / (np.hypot(*(b - a)) or 1); P.line([a - u * it.more, b + u * it.more], B.W_DIM, B.CEN, layer='dim')
            elif it.kind == 'cmark':
                for c in it.c: g = s.geo(c); s.cross(s.on(g.p), (g.r or 0) * s.scale)
            elif it.kind == 'pcd':
                a, b = s.geo(it.a), s.geo(it.b); c = s.on(a.p); R = np.linalg.norm(s.flat(b.p) - s.flat(a.p)); P.arc(c, R * s.scale, w=B.W_DIM, dash=B.CEN); t = it.t.format(s.sh.num(2 * R)); s.log(it, 2 * R, t); it.out = None; s.leader(c, R * s.scale, t, it)
            elif it.kind == 'swing': s.swing(it)
            elif it.kind == 'ang': s.angle(it)
    def aligned(s, it):
        P = s.P; ga, gb = s.geo(it.a), s.geo(it.b); a, b = s.on(ga.p), s.on(gb.p); val = np.hypot(*(b - a)) / s.scale; t = it.t.format(s.sh.num(val)); s.log(it, val, t); u = (b - a) / (np.hypot(*(b - a)) or 1); n = np.array([-u[1], u[0]]); w = tw(t, TXT); q, z = a + n * it.out, b + n * it.out
        if it.out:
            for f, g in ((a, q), (b, z)): v = np.sign(it.out) * n; P.line([f + v, g + v * 1.8])
        if np.hypot(*(b - a)) >= w + 8:
            P.line([q, z]); P.arrow(q, -u); P.arrow(z, u); g = math.degrees(math.atan2(u[1], u[0])); g = (g + 90) % 180 - 90 if abs(g) != 90 else 90; m = np.array([-math.sin(math.radians(g)), math.cos(math.radians(g))]); c = (q + z) / 2 + m; P.text(c[0], c[1], t, TXT, 'c', 'b', g, halo=True)
        else:                                                     # arrows from outside, number at the end of one of them
            P.line([q - u * 6, q]); P.arrow(q, u); P.line([z, z + u * 6]); P.arrow(z, -u); best = None
            for e, v in ((z + u * 6, u), (q - u * 6, -u)):
                f = math.degrees(math.atan2(v[1], v[0])); k = P.find_spot(w, CAP * TXT, e, 0, angs=it.angs or [f + x for x in (0, 20, -20, 45, -45, 70, -70)], lens=(.5, 3, 6, 10, 15, 20, 28, 38, 50, 64), tail=1.5, home=(*s.vlo, *s.vhi))
                if k and (best is None or k[0] < best[0]): best = k
            _, st, el, sh, c = best; P.line([st, el, sh]); P.text(c[0], c[1], t, TXT, 'c', 'm'); s.lo = np.minimum(s.lo, c - [w / 2, 2]); s.hi = np.maximum(s.hi, c + [w / 2, 2])
            if best[0] > 12: P.warn.append('tight spot for %r in %s' % (t, s.name))
    def swing(s, it):
        P = s.P; m = next(m for m in s.m.motions if m['name'] == it.m); p0, ax = s.m.axis(m); c = s.on(p0); z = vec(it.zero); out = []
        def way(deg): v = (rot((0, 0, 0), ax, math.radians(deg)) @ [*z, 1])[:3]; q = s.flat(v); return q / np.hypot(*q)
        s.cross(c, 1.5); P.line([c, c + way(0) * (it.r + 4)], B.W_DIM, B.CEN)
        for deg, wd in zip(m['limits'], it.words):
            if not deg: continue
            L = np.array([c + way(q) * it.r for q in np.linspace(0, deg, max(8, int(abs(deg) / 3)))]); P.line(L); P.arrow(L[-1], L[-1] - L[-2]); P.arrow(L[0], L[0] - L[1]); P.line([c + way(deg) * min(8, it.r / 3), c + way(deg) * (it.r + 4)])
            t = wd.format(num(abs(deg))); s.sh.log.append(dict(view=s.name, kind='range of ' + it.m, value=deg, text=t, picks=['MOTIONS'])); w = tw(t, TXT); best = None
            for f in (.5, .4, .6, .3, .7, .2, .8):
                for e in (2, 4, 7, 10):
                    v = way(deg * f); q = c + v * (it.r + e) + np.sign(v) * [w / 2, 1.5] * np.abs(v); k = sum(P.count(l, P.box_of(q[0], q[1], w + 1.5, 4.5, 'c', 'm', 0)) * x for l, x in (('txt', 9), ('obj', 3), ('dim', 1), ('no', 9))) + e * .1 + 500 * (not P.inside(P.box_of(q[0], q[1], w + 1.5, 4.5, 'c', 'm', 0)))
                    if best is None or k < best[0]: best = (k, q)
            P.text(*best[1], t, TXT, 'c', 'm', halo=best[0] > 1)
        q = np.array([c + way(a) * (it.r + 4) for a in np.linspace(*m['limits'], 40)]); s.lo = np.minimum(s.lo, q.min(0)); s.hi = np.maximum(s.hi, q.max(0))
    def angle(s, it):
        P = s.P; G = [s.geo(it.a), s.geo(it.b)]; D = []
        for g in G: v = s.flat(g.dir if g.dir is not None else np.cross(g.n, s.d)); D.append(v / np.hypot(*v))
        M = [s.on(g.p) for g in G]; X = np.stack([D[0], -D[1]], 1)
        if abs(np.linalg.det(X)) < 1e-6: P.warn.append('angle between parallel edges in ' + s.name); return
        c = M[0] + D[0] * np.linalg.solve(X, M[1] - M[0])[0]; A = [math.degrees(math.atan2(*(m - c)[::-1])) for m in M]; e = (A[1] - A[0] + 180) % 360 - 180; val = abs(e); t = it.t.format(num(val, 1)); s.log(it, val, t)
        tight = math.radians(abs(e)) * it.r < 9; more = math.degrees(6.5 / it.r) * np.sign(e) if tight else 0; P.arc(c, it.r, A[0] - more, A[0] + e + more); q = lambda a: np.array([math.cos(math.radians(a)), math.sin(math.radians(a))])
        for a, sg in ((A[0], 1), (A[0] + e, -1)): v = q(a + 90) * np.sign(e) * sg; P.arrow(c + q(a) * it.r, v if tight else -v)
        for m, a, g in zip(M, A, G): far = np.hypot(*(s.on(g.pts) - c).T).max(); P.line([c + q(a) * far, c + q(a) * (it.r + 2)]) if far < it.r else None
        v = q(A[0] + e / 2); w = tw(t, TXT); p = c + v * (it.r + 2.2) + v * [w / 2, 1.6]; P.text(*p, t, TXT, 'c', 'm', halo=True)
    def title(s):
        g = s.it.__dict__.get; c = g('label'); t = (g('title') or '').upper() or ('SECTION %s–%s' % (c, c) if s.cut is not None and c and not s.r else 'DETAIL %s' % c if s.parent is not None else s.name.upper()); sc = '' if abs(s.scale - s.sh.scale) < 1e-9 else '  %s' % scale_name(s.scale / F)
        if t == '-': return
        P = s.P; z = TXT + .4; wt, ws = tw(t, z, True), tw(sc.strip(), TXT); w = wt + (ws + 2.5 if sc else 0); x = (s.vlo[0] + s.vhi[0]) / 2; best = None
        for pen, y in [(0, g('title_y'))] if g('title_y') else [(i * .3, s.lo[1] - 4.2 - i * 1.5) for i in range(12)] + [(8 + i * .3, s.hi[1] + 7.5 + i * 1.5) for i in range(12)]:       # under the view, else above it
            bx = P.box_of(x, y, w + 4, 5, 'c', 't', 0); k = pen + 20 * (not P.inside(bx)) + 9 * (P.count('obj', bx) > 0) + 6 * (P.count('dim', bx) > 0) + 9 * (P.count('txt', bx) > 0) + 9 * (P.count('no', bx) > 0) + 20 * any((bx.max(0) > v.vlo).all() and (bx.min(0) < v.vhi).all() for v in s.sh.views.values())
            if best is None or k < best[0]: best = (k, y)
        y = best[1]; P.text(x - w / 2, y, t, z, 'l', 't', bold=True)
        if sc: P.text(x + w / 2, y - .2, sc.strip(), TXT, 'r', 't')
        s.lo[1] = min(s.lo[1], y - 4); s.hi[1] = max(s.hi[1], y)
    def marks(s):
        """In the parent view: the cutting line of a section, or the circle of a detail."""
        g = s.it.__dict__.get; P = s.P
        if s.r and s.parent is None: return
        if s.r:
            q = s.parent; c = q.pap(s.c2); R = s.r * q.scale; P.arc(c, R, w=B.W_THIN, layer='dim'); b = P.find_spot(tw(g('label'), 6, True), 4.3, c, R, lens=(2, 4, 6, 9, 13, 18), tail=1.5); P.line([b[1], b[2], b[3]]); P.text(*b[4], g('label'), 6, 'c', 'm', bold=True)
        elif s.cut is not None and g('mark_in'):
            for nm in [g('mark_in')] if isinstance(g('mark_in'), str) else g('mark_in'):
                q = s.sh.views[nm]; v = q.flat(s.d); assert np.hypot(*v) > .999, 'the section is not seen edge-on in ' + nm; t = np.array([-v[1], v[0]]); c = (q.vlo + q.vhi) / 2; o = q.pap(v * s.cut); c = c + v * ((o - c) @ v); L = max(abs(t @ (q.vhi - q.vlo)), 8) / 2
                P.line([c - t * (L + 6), c + t * (L + 6)], B.W_DIM, B.CEN)
                for e in (-1, 1):
                    k = c + t * e * (L + 6); P.line([k - t * e * 6, k], .7); P.line([k, k - v * 6.]); P.arrow(k - v * 7, -v, 3.4); f = k - v * 3.5 + t * e * 3.2; P.text(*f, g('label'), 6, 'c', 'm', bold=True); q.lo = np.minimum(q.lo, np.minimum(f, k) - 2.5); q.hi = np.maximum(q.hi, np.maximum(f, k) + 2.5)
    # ------------------------------------------------------------ hole tags, balloons, name labels
    def tag_holes(s, spec):
        P = s.P; H = s.sh.holes(spec.get('part') or s.ids[0], s.d, None); dm = spec.get('dmax', 30); H = [h for h in H if h['d'] <= dm and spec.get('dmin', 0) <= h['d']]; zero = spec['datum'].get(s.m, s).p if spec.get('datum') is not None else np.zeros(3); G = {}
        if 'keep' in spec: H = [h for h in H if spec['keep'](h)]
        for h in H:
            lo, hi = h['mlo'], h['mhi']; dep = 0 if h['through'] else round((h['hi'] - h['lo']), 1); G.setdefault((h['kind'], round(h['d'], 2), dep, round(h.get('L', 0), 1), round(h['sink'] or 0, 1), tuple((round(a, 1), round(c - b, 1)) for a, b, c in h['steps']), s.sh.bk.hole_use(s.sh.holes_part(spec.get('part') or s.ids[0]), h), next((t for d0, t in (spec.get('add') or {}).items() if abs(d0 - h['d']) < .02), '')), []).append(h)
        rows = []; f0 = s.flat(zero); o = s.on(zero)
        for u, e in ((np.array([1., 0]), 'X'), (np.array([0, 1.]), 'Y')):
            C = [(L, P.box_of(*(o + u * (L + 2.6)), 4, 4, 'c', 'm', 0)) for L in (9, 7.5, 11, 13, 6, 15, 18, 22, 26)]; L = min(C, key=lambda t: 5 * (P.count('obj', t[1]) > 0) + 5 * (P.count('txt', t[1]) > 0) + abs(t[0] - 9) * .1)[0]
            P.line([o, o + u * L], .3); P.arrow(o + u * L, u, 2.4); hid = P.count('obj', P.box_of(*(o + u * (L + 2.6)), 3, 3, 'c', 'm', 0)) > 0; P.text(*(o + u * (L + 2.6)), e, SMALL, 'c', 'm', halo=hid, check=not hid)
        P.arc(o, 1.3, w=.3, layer='dim'); todo = []
        for i, (k, L) in enumerate(sorted(G.items(), key=lambda t: (t[0][0], -t[0][1], t[0][2]))):
            let = 'ABCDEFGHJKLMNPQRSTUVWXYZ'['ABCDEFGHJKLMNPQRSTUVWXYZ'.index(spec.get('first', 'A')) + i]; q = [s.flat(h['c']) - f0 for h in L]; order = sorted(range(len(L)), key=lambda j: (-round(q[j][1], 1), round(q[j][0], 1)))
            for n, j in enumerate(order):
                h = L[j]; tag = let + (str(n + 1) if len(L) > 1 else ''); c = s.on(h['c']); ex = []
                if h['sink']: ex.append('countersunk Ø' + num(h['sink'], 1))
                ex += ['Ø%s, %s deep' % (num(a), num(c2 - b, 1)) for a, b, c2 in h['steps']]
                if k[6]: ex.append(k[6])
                if k[7]: ex.append(k[7])
                size = 'Ø' + num(h['d']) if h['kind'] == 'hole' else '%s × %s' % (num(h['d']), num(h['L']))
                seen = h['through'] or (h['near_up'] if s.d.sum() > 0 else h['near_dn'])
                rows.append([tag, '%.2f' % (q[j][0] + 0.), '%.2f' % (q[j][1] + 0.), size, 'through' if h['through'] else num(h['hi'] - h['lo'], 1) + ' deep', ', '.join(ex + ([] if seen else ['from the other side']) + (['slot at %d°' % (round(math.degrees(math.atan2(h['u'] @ s.up, h['u'] @ s.right))) % 180)] if h['kind'] == 'slot' else []) + (['open to one side'] if h.get('cut_open') else []))]); todo.append((tag, c, max(h['d'], h.get('L', 0)) / 2 * s.scale))
        s.hole_rows = rows; s.put_tags(todo)
    def put_tags(s, todo, bold=False):
        P = s.P
        for tag, c, r in todo:
            w = tw(tag, TXT); best = None
            for e in (.9, 1.8, 3, 4.5):
                for a in (45, 135, -45, -135, 0, 180, 90, -90):
                    v = np.array([math.cos(math.radians(a)), math.sin(math.radians(a))]); p = c + v * (r + e) + np.sign(np.round(v, 3)) * [w / 2, CAP * TXT / 2]; b = P.box_of(*p, w + .8, CAP * TXT + .8, 'c', 'm', 0); k = 30 * any(np.hypot(*(p - c2)) < r2 + .5 for _, c2, r2 in todo) + 60 * (P.count('txt', b) > 0) + P.count('txt', b) + 3 * P.count('obj', b) + P.count('dim', b) + e
                    if best is None or k < best[0]: best = (k, p)
            if best[0] < 6: P.text(*best[1], tag, TXT, 'c', 'm')
            else:
                b = P.find_spot(w, CAP * TXT, c, r, lens=(3, 5, 7, 9, 12, 15, 19, 24, 30), tail=1.2, pad=.6)
                if b[0] < 12 or b[0] < best[0]: P.line([b[1], b[2], b[3]]); P.text(*b[4], tag, TXT, 'c', 'm')
                else: P.text(*best[1], tag, TXT, 'c', 'm', halo=True)
    def tag_screws(s, spec):
        """Letter of its row in the screw table beside every screw of the named rows. A small cross marks the screw's axis."""
        todo = []
        for h in s.sh.bk.screws():
            if h['letter'] not in spec: continue
            if h['id'] not in s.ids: s.P.warn.append('%s: %s is not in this view' % (s.name, h['id'])); continue
            if abs(h['ax'] @ s.d) < .99: s.P.warn.append('%s: screw %s is not seen end-on' % (s.name, h['id'])); continue
            if h['ax'] @ s.d > 0: s.P.warn.append('%s: screw %s is seen from its tip' % (s.name, h['id']))
            c = s.on(h['head']); s.cross(c, h['dh'] / 2 * s.scale - .9); todo.append((h['letter'], c, h['dh'] / 2 * s.scale))
        s.put_tags(todo); s.sh.shown = getattr(s.sh, 'shown', []) + [t[0] for t in todo]
    def label_columns(s, items, x, y=None, step=9., balloon=False):
        """items: {part: text}. Labels in two columns left and right of the view, leaders end on a dot on the part."""
        P = s.P; A = {k: s.pap(q) for k, q in s.m.spots(s, [k for k in items]).items()}
        for k in items:
            if k not in A and set(s.m.ids(k)) & set(s.ids): P.warn.append('%s: %s cannot be seen, so it has no label' % (s.name, k))
        cx = (s.vlo[0] + s.vhi[0]) / 2; xs = x or (s.lo[0] - 14, s.hi[0] + 14); y0, y1 = y or (s.vlo[1], s.vhi[1]); K = sorted(A, key=lambda k: A[k][0]); room = int((y1 - y0) / step) + 1; n = len(K); nl = min(max(sum(A[k][0] < cx for k in K), n - room), room) if xs[0] is not None and xs[1] is not None else (n if xs[1] is None else 0)
        for sg, X, L in ((-1, xs[0], K[:nl]), (1, xs[1], K[nl:])):
            if not L: continue
            L = sorted(L, key=lambda k: A[k][1]); Y = np.array([A[k][1] for k in L]); 
            for _ in range(400):                                  # push labels apart, keep them near their parts
                d = np.diff(Y); bad = d < step - 1e-6
                if not bad.any(): break
                for i in np.where(bad)[0]: e = (step - (Y[i+1] - Y[i])) / 2 + .01; Y[i] -= e; Y[i+1] += e
            Y += max(0, y0 - Y.min()); Y -= max(0, Y.max() - y1)
            if Y.min() < y0 - 1e-6 and (len(Y) - 1) * step <= y1 - y0:                # too spread out: close the gaps from the bottom up, then from the top down
                for i in range(len(Y)): Y[i] = max(Y[i], y0 if not i else Y[i-1] + step)
                for i in reversed(range(len(Y))): Y[i] = min(Y[i], y1 if i == len(Y) - 1 else Y[i+1] - step)
            el = [np.array([X, q]) for q in Y]
            for _ in range(len(L) ** 2):                          # no two leaders may cross
                sw = False
                for i in range(len(L)):
                    for j in range(i + 1, len(L)):
                        if LineString([A[L[i]], el[i]]).crosses(LineString([A[L[j]], el[j]])): L[i], L[j] = L[j], L[i]; sw = True
                if not sw: break
            for k, e in zip(L, el):
                t = str(items[k]); P.dot(A[k]); s.sh.ends.append((s, A[k], t)); P.line([A[k], e], layer='dim')
                if balloon: c = e + [sg * 4.2, 0]; P.arc(c, 4.2, w=B.W_THIN, layer='txt'); P.text(*c, t, TXT, 'c', 'm', check=False)
                else: P.line([e, e + [sg * 2.5, 0]], layer='dim'); P.text(e[0] + sg * 3.4, e[1], t, TXT, 'l' if sg > 0 else 'r', 'm')
                w = 9 if balloon else tw(t, TXT) + 5; s.lo = np.minimum(s.lo, e - [w if sg < 0 else 0, 3]); s.hi = np.maximum(s.hi, e + [w if sg > 0 else 0, 3])

def scale_name(k):
    for a, b in ((1, 1), (2, 1), (3, 1), (4, 1), (5, 1), (8, 1), (10, 1), (1, 2), (3, 2), (5, 2), (3, 4), (4, 5), (7, 4), (2, 3), (3, 5), (1, 3), (1, 4), (2, 5), (9, 10), (6, 5), (7, 5), (5, 4), (4, 3)):
        if abs(k - a / b) < 1e-6: return '%d:%d' % (a, b)
    return '%g:1' % k if k >= 1 else '1:%.3g' % (1 / k)

# ---------------------------------------------------------------- one sheet
class Sheet:
    def __init__(s, bk, spec, n, N): s.bk, s.m, s.spec, s.n, s.N = bk, bk.m, spec, n, N; s.scale = spec.get('scale', 1.) * F; s.views = {}; s.log = []; s.ends = []; s.page = Page(297 * F, 210 * F)
    def num(s, v): return num(v, s.spec['places']) if s.spec.get('places') == 1 else num(v)
    def style(s, id):
        p = s.bk.parts.get(s.m.byid[id].name, {}); h = p.get('hatch')
        if h is not None: return h if isinstance(h, dict) else dict(angle=h)
        i = [q.name for q in s.m.home].index(s.m.byid[id].name); return dict(angle=(45, 135, 30, 120, 60, 150)[i % 6], gap=(2., 1.6, 2.4, 1.3)[i // 6 % 4])
    def holes(s, id, d, cut=None):
        id = s.m.ids(id)[0]; k = (id, tuple(np.round(np.abs(d), 4))); c = s.bk.memo
        if k not in c:
            c[k] = find_holes(s.m.byid[id], np.abs(d) if (np.abs(d) > .999).any() else d)
            for h in c[k]: h['ax'] = np.abs(d) if (np.abs(d) > .999).any() else unit(d)
        return [h for h in c[k] if cut is None or abs(h['c'] @ d) <= abs(cut) + 1e9 and min(h['lo'] * np.sign(d.sum()), h['hi'] * np.sign(d.sum())) < cut]
    def holes_part(s, spec): return s.m.ids(spec)[0]
    def count_circles(s, part, g, d):
        Q = []
        for i in s.m.posed(s.m.ids(part)):
            for c in i.curves:
                if c['type'] == 'circle' and c['span'] > 6.2 and abs(c['r'] - g.r) < .004 and abs(c['ax'] @ g.ax) > .9999:
                    q = c['c'] - g.ax * (c['c'] @ g.ax)
                    if all(np.linalg.norm(q - z) > .05 for z in Q): Q.append(q)
        return len(Q)
    def print_match(s, id): return s.bk.print_match(id)
    def build(s):
        P = s.page; S = s.spec; L = S['items']; part = S.get('part'); pi = dict(s.bk.parts.get(part, {})) if part else {}; V = [i for i in L if i.kind == 'view']
        for it in V: s.views[it.name] = PV(s, it)
        main = next((v for v in s.views.values() if v.it.look == 'front' and v.cut is None), None)          # third angle: each view must lie on the side it is seen from
        for v in s.views.values():
            if main is None or v is main or v.parent is not None or v.cut is not None or v.ids != main.ids or v.it.look not in LOOK: continue
            dx, dy = (v.lo + v.hi - main.lo - main.hi) / 2; ok = dict(right=dx > 0, back=True, left=dx < 0, top=dy > 0, bottom=dy < 0).get(v.it.look, True)
            if not ok: P.warn.append('third angle: "%s" belongs on the %s side of "%s"' % (v.name, dict(top='upper', bottom='lower').get(v.it.look, v.it.look), main.name))
            if ok and v.it.look in ('right', 'left') and (abs(v.o[1] - main.o[1]) > .01 or v.scale != main.scale) or ok and v.it.look in ('top', 'bottom') and (abs(v.o[0] - main.o[0]) > .01 or v.scale != main.scale): P.warn.append('"%s" is not lined up with "%s": use its name in at=' % (v.name, main.name))
        if part and pi.get('file'): s.print_match(part)
        B.frame(P, dict(s.bk.info, all=S.get('all', 'the whole robot')), s.n, s.N, S.get('scale_text') or scale_name(s.scale / F), pi, S['title'])
        s.block = P.map['txt'].astype(int).copy()                  # the title block's own words
        flat = any(i.look is None or not isinstance(i.look, str) or 'iso' not in i.look for i in V)      # a ruler makes no sense on a sheet with slanted pictures only
        if S.get('bar', (16, 14) if flat else None): B.scale_bar(P, *S.get('bar', (16, 14)), s.scale)
        for it in L:
            if it.kind == 'words': P.keep_off(it.at[0], it.at[1] - P.para(*it.at, it.lines, it.size, title=it.title), it.at[0] + max([tw(q, it.size) for q in it.lines] + [tw(it.title or '', TXT, True)]), it.at[1])
            if it.kind == 'table': P.table(*it.at, it.head, it.rows, align=it.align, title=it.title)
            if it.kind == 'facts': s.facts(it)
            if it.kind == 'parts': s.parts(it)
            if it.kind == 'draw': it.f(P, s)
            if it.kind == 'shape': s.shape(it)
            if it.kind == 'screwtable': s.screw_table(it)
            if it.kind == 'screwtotals': n = {}; [n.__setitem__(h['type'], n.get(h['type'], 0) + 1) for h in s.bk.screws()]; s.totals = n; P.table(*it.at, ['Pieces', 'Screw'], [[v, k.replace(' x ', ' × ')] for k, v in n.items()] + [[sum(n.values()), 'screws in the whole robot']], align='rl', title='All screws together')
        for v in s.views.values(): v.draw()
        for v in s.views.values():
            if v.r is None: v.marks()
        for v in s.views.values(): v.others('first')
        for v in s.views.values():
            if v.it.__dict__.get('holes') is not None: v.tag_holes(v.it.holes)
            if v.it.__dict__.get('screws') is not None: v.tag_screws(v.it.screws)
        for it in L:
            if it.kind == 'draw2': it.f(P, s)
        for it in L:
            if it.kind == 'holes':
                R = s.views[it.view].hole_rows; x, y = it.at; k = hm = 0
                while k < len(R): w, h = P.table(x, y, ['Hole', 'X', 'Y', 'Size', 'Depth', 'Remarks'], R[k:k + it.max_rows], align='lrrlll', title=it.title if not k else it.title + ', continued'); x += w + 6; k += it.max_rows; hm = max(hm, h)
                P.text(it.at[0], y - hm - 2.5, 'X and Y start at the small circle in “%s”.' % it.view, SMALL, 'l', 't')
        for v in s.views.values():
            for k in ('labels', 'balloons'):
                q = v.it.__dict__.get(k)
                if q: q = dict(q); x, y, st = q.pop('_x', None), q.pop('_y', None), q.pop('_step', 9.5 if k == 'balloons' else 8.); v.label_columns(q or s.bk.numbers, x, y, st, k == 'balloons')
        for v in s.views.values():
            if v.r is not None: v.marks()
        for v in s.views.values(): v.linear()
        for v in s.views.values(): v.title()
        for v in s.views.values(): v.others()
        for it in L:
            if it.kind == 'last': it.f(P, s)
        s.audit()
        if getattr(P, 'signs', 0): B.guess_strip(P, S.get('guess') or s.bk.info['guess'])
        elif S.get('guess'): P.warn.append('the sign for assumed sizes is explained but not used')
        return P
    def audit(s):
        """Every leader must end inside its own view; nothing may reach into the title block or out of the frame."""
        P = s.page; k = B.RES; x0, y0, x1, y1 = P.frame; bx, top = x1 - B.BLOCK[0], y0 + B.BLOCK[1] + (8 if getattr(P, 'signs', 0) else 0)
        for v, p, t in s.ends:
            p = np.asarray(p, float); ok = np.hypot(*(p - v.pap(v.c2))) <= v.r * v.scale + .05 if v.r else ((p >= v.vlo - .3) & (p <= v.vhi + .3)).all()
            if not ok: P.warn.append('AUDIT leader end of %r is outside "%s"' % (t, v.name))
        for n in ('obj', 'dim', 'txt'):
            m = P.map[n].astype(int) - (s.block if n == 'txt' else 0) > 0; r = lambda a, b, c, d: int(m[max(0, int((P.h - d) * k)):int((P.h - b) * k), max(0, int(a * k)):int(c * k)].sum())
            if r(bx + .5, y0 + .5, x1, top - .5): P.warn.append('AUDIT %s reaches into the title block' % n)
            if r(0, 0, x0 - .5, P.h) or r(x1 + .7, 0, P.w, P.h) or r(0, 0, P.w, y0 - .5) or r(0, y1 + .7, P.w, P.h): P.warn.append('AUDIT %s runs out of the frame' % n)
        s.audited = len(s.ends)
    def shape(s, it):
        P = s.page; (x, y), w, h, r = it.at, it.w * F, it.h * F, it.r * F; q = np.linspace(0, math.pi / 2, 40); p = np.concatenate([np.stack([x + sx * (w / 2 - r) + r * np.cos(q + a), y + sy * (h / 2 - r) + r * np.sin(q + a)], 1) for sx, sy, a in ((1, 1, 0), (-1, 1, math.pi / 2), (-1, -1, math.pi), (1, -1, 1.5 * math.pi))]); P.line(p, .2, close=True, layer='obj')
        if it.check:
            w0, h0, r0 = it.w, it.h, it.r; got = [abs(np.linalg.norm(a.get(s.m).p - b.get(s.m).p)) for a, b in it.check[:2]] + [it.check[2].get(s.m).r]
            for n, a, b in zip(('width', 'height', 'corner'), got, (w0, h0, r0)):
                if abs(a - b) > .05: P.warn.append('template %s is %.2f but the model has %.2f' % (n, b, a))
        for a, b, c in (((x - w / 2, y), (1, 0), w), ((x, y - h / 2), (0, 1), h)):
            a, b = np.array(a), np.array(b, float); o = np.array([0, 0.]); P.line([a, a + b * c], B.W_DIM, layer='dim'); P.arrow(a, -b); P.arrow(a + b * c, b)
        P.text(x - w / 4, y + 1.2, num(w / F), TXT, 'c'); P.text(x - 1.2, y + h / 4, num(h / F), TXT, 'c', 'b', 90); d = r * (1 - math.sqrt(.5)); c = np.array([x + w / 2 - d, y + h / 2 - d]); e = c - 9; P.line([c, e, e - [3, 0]]); P.arrow(c, (1, 1)); P.text(e[0] - 4, e[1], 'R' + num(r / F), TXT, 'r', 'm')
        s.log += [dict(view='template', kind=k, value=v / F, text=num(v / F), picks=['given']) for k, v in (('width', w), ('height', h), ('corner', r))]
    def screw_table(s, it):
        rows = []; side = {(0, 0, 1): 'below', (0, 0, -1): 'above', (0, 1, 0): 'the front', (0, -1, 0): 'behind', (1, 0, 0): 'the left', (-1, 0, 0): 'the right'}
        for l in it.letters:
            H = [h for h in s.bk.screws() if h['letter'] == l]; g = H[0]['group']; D = {tuple(np.round(h['ax']).astype(int) + 0) for h in H}; e = [h['hold'] for h in H]
            into = next(p for p in [s.bk.parts.get(s.m.byid[s.m.ids(g['into'])[0]].name, {}).get('label') or s.m.byid[s.m.ids(g['into'])[0]].name]); into = g.get('say') or into
            rows.append([l, len(H), H[0]['type'].replace(' x ', ' × ').replace(' (DIN 965)', '').replace(' (ISO 10642)', ''), g['through'], into, ' and '.join(side[d] for d in D), num(min(e), 1) if max(e) - min(e) < .11 else '%s to %s' % (num(min(e), 1), num(max(e), 1))]); s.log += [dict(view='screw table', kind='screws', value=len(H), text=l, picks=[h['id'] for h in H]), dict(view='screw table', kind='thread in', value=round(min(e), 3), text=rows[-1][-1], picks=[g['into']])]
        s.page.table(*it.at, ['', 'Pieces', 'Screw', 'Goes through', 'Into', 'Put in from', 'Thread in'], rows, align='crlllll', title=it.title)
    def facts(s, it):
        r = s.print_match(it.part); a = r['size']; p = s.bk.parts.get(it.part, {}); ok = r['M'] is not None
        L = ['Lies %s × %s, %s high' % tuple('%.1f' % v for v in a)] + list(p.get('print', [])); ok or s.page.warn.append('print file and model differ')
        h = s.page.para(*it.at, L, title='Printing'); s.page.keep_off(it.at[0], it.at[1] - h, it.at[0] + max(tw(q, SMALL) for q in L), it.at[1])
    def parts(s, it):
        rows = [dict(r, no=r['no'] + it.__dict__.get('start', 0)) for r in s.bk.part_rows(it.items)]; x, y = it.at; N = {'no': ('No.', 'r'), 'label': ('Part', 'l'), 'qty': ('Pieces', 'r'), 'made': ('Made of or bought', 'l'), 'file': ('Print file', 'l')}; k = 0
        while k < len(rows): w, h = s.page.table(x, y, [N[c][0] for c in it.columns], [[str(r[c]) for c in it.columns] for r in rows[k:k + it.split]], align=''.join(N[c][1] for c in it.columns), title=it.title if not k else None); x += w + 5; k += it.split

# ---------------------------------------------------------------- the whole set
class Book:
    def screws(s):
        """Every screw of the STEP with its row in model.json, its axis, head, shaft, and how much of the shaft sits in the part that holds it."""
        if hasattr(s, '_screws'): return s._screws
        import trimesh
        f = os.path.join(s.m.cache, 'screws_%s_%s.pkl' % (s.m.key, hashlib.sha1((repr(s.f.SCREWS) + str(bp_cad.VER)).encode()).hexdigest()[:10]))
        if os.path.exists(f): s._screws = pickle.load(open(f, 'rb')); return s._screws
        H = [i for i in s.m.home if i.name in ('Screw', 'Flat-head screw', 'Small flat-head screw')]; out = []; used = set(); mesh = {}
        def tm(k): P, T = s.m.byid[k].mesh; mesh.setdefault(k, trimesh.Trimesh(P, T, process=True)); return mesh[k]
        for g, q in zip(s.f.J['screws']['list'], s.f.SCREWS):
            for c in g['centres_mm']:
                d, k = min((np.linalg.norm(i.bbox.mean(0) - c), i.id) for i in H if i.id not in used); used.add(k)
                if d > .15: print('  !! no screw in the STEP at', c, g['type'])
                i = s.m.byid[k]; cy = [f for f in i.faces if f['type'] == 'cyl' and not f['hollow']]; rn = float(g['type'].split()[0][1:]) / 2; sh = max([f for f in cy if abs(f['r'] - rn) < .02], key=lambda f: f['h'][1] - f['h'][0]); a = sh['o'] + sh['ax'] * sh['h'][0]; b = sh['o'] + sh['ax'] * sh['h'][1]; m = i.bbox.mean(0)
                if np.linalg.norm(a - m) > np.linalg.norm(b - m): pass
                R = max(f['r'] for f in i.faces if f['type'] in ('cyl', 'cone')); hd = max([f for f in i.faces if f['type'] in ('cyl', 'cone') and f['r'] > rn + .1 and not f['hollow']], key=lambda f: f['r']); hp = hd['o'] + hd['ax'] * sum(hd['h']) / 2
                if np.linalg.norm(b - hp) < np.linalg.norm(a - hp): a, b = b, a                          # a: under the head, b: tip
                ax = unit(b - a); E = i.rough @ ax; hold = 0; side = np.cross(ax, (0, 0, 1.) if abs(ax[2]) < .9 else (1., 0, 0)); side2 = np.cross(ax, side); T = [tm(z) for z in s.m.ids(q['into'])]; G = []
                for w in np.linspace(0, 2 * math.pi, 16, False):                          # length of shaft with material right around it
                    o = a + (side * math.cos(w) + side2 * math.sin(w)) * (rn + .12); t = np.arange(.025, np.linalg.norm(b - a), .05); P = o + ax * t[:, None]; G.append(max(z.contains(P).sum() for z in T) * .05)
                hold = float(np.median(G)); out.append(dict(id=k, type=g['type'], letter=q['letter'], ax=ax, a=a, b=b, r=rn, dh=2 * R, head=a - ax * 0 + ax * ((E.min() - a @ ax)), hold=hold, group=q))
        if len(used) != len(H): print('  !! %d screws in the STEP, %d in model.json' % (len(H), len(used)))
        s._screws = out; pickle.dump(out, open(f, 'wb')); return out
    def hole_use(s, id, h):
        """What sits in a hole of a part: words for the remarks."""
        if not hasattr(s.f, 'SCREWS'): return ''
        ax = None; W = []
        for q in s.screws():
            d = q['ax']; c = h['c'] - q['a']; e = c - d * (c @ d)
            if np.linalg.norm(e) > .35 or 'ax' in h and abs(h['ax'] @ d) < .99: continue
            C = np.abs(d); lo, hi = sorted((q['a'] @ C, q['b'] @ C)); s1, s2 = (h['c'] @ C) - (h['mhi'] - h['mlo']) / 2, (h['c'] @ C) + (h['mhi'] - h['mlo']) / 2; o = min(hi, s2) - max(lo, s1)
            if o < .3: continue
            nm = q['type'].split(',')[0].replace(' self-tapping', '').replace(' machine screw', '').replace(' x ', ' × ').replace(' pan head', '').replace(' (ISO 10642)', '').replace(' flat head', ''); fl = ' flat head' if 'flat' in q['type'] else ''
            W.append('%s%s cuts its thread, %s in' % (nm, fl, num(o, 1)) if h['d'] < 2 * q['r'] - .05 else 'for %s%s' % (nm, fl))
        for i in s.m.home:
            if i.name not in ('Heat-set insert', 'M3 nut'): continue
            f = max([f for f in i.faces if f['type'] == 'cyl'], key=lambda f: f['h'][1] - f['h'][0]); d = f['ax']; c = h['c'] - f['o']
            if 'ax' in h and abs(h['ax'] @ d) < .99 or np.linalg.norm(c - d * (c @ d)) > .35: continue
            C = np.abs(d); b = np.sort(i.rough @ C); o = min(b[-1], h['hi']) - max(b[0], h['lo'])
            if i.name == 'Heat-set insert' and o > 3: W = ['heat-set insert M3 × 5.7'] + ([] if len(s.m.ids(id)) and any('flat' in w or 'M3' in w for w in W) else [])
        return ', '.join(dict.fromkeys(W))
    def __init__(s, path, budget=None):
        sp = importlib.util.spec_from_file_location('sheets', path); f = importlib.util.module_from_spec(sp); sp.loader.exec_module(f); s.f = f; here = os.path.dirname(os.path.abspath(path)); s.out = os.path.join(here, getattr(f, 'OUT', 'out')); os.makedirs(s.out, exist_ok=True)
        s.m = Model(f.STEP, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'cache'), getattr(f, 'MOTIONS', ()), getattr(f, 'GROUPS', {})); s.parts = f.PARTS; s.info = f.INFO; s.memo = {}; s.stl = getattr(f, 'PRINT_DIR', None); s.m.deadline = time.time() + budget if budget else None
        s.sheets = f.SHEETS; s.numbers = {}; s.dry = 'audit' in sys.argv
        for r in s.part_rows(): s.numbers[r['key']] = r['no']
    def part_rows(s, items=None):
        """Parts list straight from the STEP: one row per name, counted. ITEMS in the data file may fix order and grouping."""
        out = []; items = items or getattr(s.f, 'ITEMS', None) or list(dict.fromkeys(i.name for i in s.m.home))
        for n, k in enumerate(items):
            I = s.m.ids(k); p = s.parts.get(k) or s.parts.get(s.m.byid[I[0]].name, {}); out.append(dict(no=n + 1, key=k, label=p.get('label', k), qty=p.get('qty') or len(I) * p.get('times', 1), made=p.get('made') or p.get('material', ''), file=p.get('file', '')))
        return out
    def print_match(s, id):
        id = s.m.ids(id)[0]; nm = s.m.byid[id].name; path = os.path.join(s.stl, s.parts[nm]['file']); k = hashlib.sha1(('%s|%s|%s|%d' % (s.m.key, id, hashlib.sha1(open(path, 'rb').read()).hexdigest(), 4)).encode()).hexdigest()[:20]; f = os.path.join(s.m.cache, 'stl_%s.pkl' % k)
        if not os.path.exists(f): pickle.dump(stl_match(s.m.byid[id], path), open(f, 'wb'))
        r = pickle.load(open(f, 'rb')); 
        if r['M'] is None or abs(r['stl_volume'] / r['step_volume'] - 1) > .02: print('  !! %s and %s are not the same shape (volume %.1f / %.1f cm3)' % (nm, path, r['stl_volume'] / 1e3, r['step_volume'] / 1e3))
        return r
    def build(s, ids, dpi):
        bad = 0; N = len(s.sheets)
        for n, S in enumerate(s.sheets, 1):
            if ids and S['id'] not in ids and str(n) not in ids: continue
            t = time.time(); print('sheet %d %s' % (n, S['id']), flush=True); sh = Sheet(s, S, n, N); P = sh.build()
            if s.dry: W = list(dict.fromkeys(P.check())); print('  %d leaders checked, %s' % (sh.audited, W or 'clean')); bad += len(W); continue
            b = os.path.join(s.out, S['id']); P.save(b + '.pdf', b + '.png', dpi, 'Desk Buddy, ' + S['title'], bool(S.get('template'))); json.dump(dict(sheet=S['id'], model=os.path.basename(s.m.step), model_key=s.m.key, sizes=sh.log), open(b + '.json', 'w', encoding='utf8'), indent=1, ensure_ascii=False)
            W = P.check(); bad += len(W); W = list(dict.fromkeys(W)); print('  %d sizes, %.1f s, %s' % (len(sh.log), time.time() - t, 'clean' if not W else '%d warnings' % len(W)))
            for w in W[:40]: print('   -', w)
        return bad

def main():
    sys.stdout.reconfigure(encoding='utf8'); a = sys.argv[1:]; opt = {}
    try:
        import psutil; psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
    except Exception: pass
    for k in ('--budget', '--dpi'):
        if k in a: i = a.index(k); opt[k] = float(a[i + 1]); del a[i:i + 2]
    if len(a) < 2: print(__doc__); return
    bk = Book(a[0], opt.get('--budget')); m = bk.m
    if a[1] == 'parts':
        for r in bk.part_rows(): i = m.byid[m.ids(r['key'])[0]]; b = i.bbox; print('%3d  %-28s x%-3d  %s  from %s to %s  %.2f cm3' % (r['no'], r['key'], r['qty'], ' x '.join('%.2f' % v for v in b[1] - b[0]), b[0].round(2).tolist(), b[1].round(2).tolist(), i.volume / 1000))
    elif a[1] == 'inspect':
        i = m.byid[m.ids(a[2])[0]]; ax = a[3] if len(a) > 3 else 'z'; f3 = lambda p: '(%.2f, %.2f, %.2f)' % tuple(np.asarray(p) + 0.); print(i.id, 'box', i.bbox.round(3).tolist())
        print('holes and slots along', ax)
        for h in find_holes(i, '+' + ax): print('  %-4s d %.3f %s at %s from %.2f to %.2f %s %s %s' % (h['kind'], h['d'], 'L %.2f' % h['L'] if 'L' in h else '', f3(h['c']), h['lo'], h['hi'], 'through' if h['through'] else 'blind', 'sunk %.2f' % h['sink'] if h['sink'] else '', [tuple(round(float(v), 2) for v in q) for q in h['steps']] or ''))
        print('round faces (cyl)')
        for f in sorted([f for f in i.faces if f['type'] == 'cyl'], key=lambda f: -f['r'])[:60]: print('  d %.3f %s axis %s middle %s length %.2f, %d deg' % (2 * f['r'], 'hollow' if f['hollow'] else 'solid ', f3(f['ax']), f3(f['o'] + f['ax'] * sum(f['h']) / 2), f['h'][1] - f['h'][0], round(math.degrees(f['span']))))
        print('flat faces (pln)')
        for f in sorted([f for f in i.faces if f['type'] == 'plane'], key=lambda f: -np.ptp(f['pts'], axis=0).prod() - np.ptp(f['pts'], axis=0).max())[:70]: print('  faces %s at %s size %s' % (f3(f['n']), f3(f['mid']), np.ptp(f['pts'], axis=0).round(1).tolist()))
    elif a[1] in ('build', 'audit'):
        try: bk.build(a[2:], int(opt.get('--dpi', 130)))
        except bp_cad.OutOfTime: print('time is up: run the same command again to go on'); sys.exit(3)
    elif a[1] == 'merge':
        import pymupdf; d = pymupdf.open(); toc = []
        for n, S in enumerate(bk.sheets, 1): q = pymupdf.open(os.path.join(bk.out, S['id'] + '.pdf')); d.insert_pdf(q); toc.append([1, '%d %s' % (n, S['title']), n])
        d.set_toc(toc); d.set_metadata(dict(title='Desk Buddy blueprints', creator='Desk Buddy blueprint tool')); d.xref_set_key(d.pdf_catalog(), 'ViewerPreferences', '<</PrintScaling/None/PickTrayByPDFSize true>>'); d.save(a[2], garbage=4, deflate=True); print(a[2], len(d), 'pages')
if __name__ == '__main__': main()
