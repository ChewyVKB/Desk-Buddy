from final_base import *
FI = J['film']; FP = 'Face plate'
def film(P, s):
    E, w, h, r = film_dxf(); c = np.array([128., 178.]); pap = lambda q: c + np.asarray(q) * F; cam = cyl(FP, (1, -35.4, 115.6), d=4.4).get(s.m); a, b = cyl(FP, (59.2, -31, 43.45), d=21.4).get(s.m).p, cyl(FP, (-59.2, -31, 108.95), d=21.4).get(s.m).p; m = (a + b) / 2; cx, cz = cam.p[0] - m[0], cam.p[2] - m[2]
    for q, v, n in ((w, FI['size'][0], 'width'), (h, FI['size'][1], 'height'), (r, FI['corner_radius'], 'corner')):
        if abs(q - v) > .01: P.warn.append('film %s: DXF %.3f, model.json %.3f' % (n, q, v))
    if abs(cx - 1.0) > .05 or abs(cz - 39.4) > .05: P.warn.append('camera at %.2f, %.2f' % (cx, cz))
    for q in E: P.line(pap(q), .5, layer='obj')
    x0, x1, y0, y1 = -w / 2, w / 2, -h / 2, h / 2; g = s.m.byid[s.m.ids('Lit area*')[0]].bbox; lit = [(g[0][0] - m[0], g[0][2] - m[2]), (g[1][0] - m[0], g[0][2] - m[2]), (g[1][0] - m[0], g[1][2] - m[2]), (g[0][0] - m[0], g[1][2] - m[2])]; P.line(pap(lit), .2, PHA, .2, close=True)
    e = s.m.byid[s.m.ids('Touch screen')[0]].bbox; gl = [(e[0][0] - m[0], z - m[2]) for z in (e[0][2], e[1][2])]
    for z in (e[0][2] - m[2], e[1][2] - m[2]): P.line([pap((x0, z)), pap((x1, z))], .2, HID, .2)
    C = pap((cx, cz)); R = cam.r * F; P.arc(C, R, w=.28, dash=HID); P.line([C - [R + 2, 0], C + [R + 2, 0]], .15); P.line([C - [0, R + 2], C + [0, R + 2]], .15)
    flat_dim(P, pap((x0, y1 - r)), pap((x1, y1 - r)), F * r + 11, num(w)); flat_dim(P, pap((x0 + r, y0)), pap((x0 + r, y1)), F * r + 9, num(h)); d = r * (1 - math.sqrt(.5)); k = pap((x1 - d, y0 + d)); P.line([k, k + [7, -7], k + [10, -7]]); P.arrow(k, (-1, 1)); P.text(k[0] + 10.8, k[1] - 7, 'R%s, 4 corners' % num(r), TXT, 'l', 'm')
    k = C + np.array([.7, -.7]) * R; P.line([k, k + [5, -16], k + [8, -16]]); P.arrow(k, (-5, 16)); P.text(k[0] + 9, k[1] - 14.5, 'Camera looks through here, no hole:', TXT, 'l', 'm'); P.text(k[0] + 9, k[1] - 20.5, '%s right of the middle, %s above it' % (num(cx), num(cz)), TXT, 'l', 'm')
    P.line([pap((0, y0 - 2)), pap((0, y1 + 2))], .15, CEN); P.line([pap((x0 - 2, 0)), pap((x1 + 2, 0))], .15, CEN)
    P.text(*pap((0, -30.5)), 'lit part of the screen', SMALL, 'c', 'b', halo=True); P.text(*pap((-34, -41.6)), 'dashed lines: edges of the glass', SMALL, 'c', 'b', halo=True); P.text(c[0], c[1] - F * h / 2 - 8, 'FILM, SEEN FROM THE FRONT', TXT + .4, 'c', 't', bold=True)
    s.log += [dict(view='film', kind=n, value=round(float(v), 4), text=num(v), picks=['front-film.dxf' if n in ('width', 'height', 'corner') else 'Face plate']) for n, v in (('width', w), ('height', h), ('corner', r), ('camera x', cx), ('camera z', cz), ('camera to edge', y1 - cz - cam.r))]
    P.table(266, 262, ['Front film', ''], [['What', 'clear glossy screen film (PET)'], ['Size', '%s × %s, corners R%s' % (num(w), num(h), num(r))], ['Thickness', '%s at most' % num(FI['thickness_allowed_mm'])], ['Cutting file', 'front-film.dxf'], ['Cutting aid', 'film-template.stl (optional)'], ['Pieces', '1']], align='ll')
    P.para(266, 210, ['The film covers the glass and both black strips.', 'It is %s smaller than the black front, so placing' % num(140.4 - w), 'it by hand leaves about %s to the white rim.' % num((140.8 - w) / 2), 'The camera’s hole ends %s inside the upper edge.' % num(y1 - cz - cam.r), 'Do not cut a hole in the film.', 'That it lies flat over glass and strips is assumed. ' + GS], title='Notes')
def names(P, s):
    v = s.views['Front edge, cut']
    for q, e, n in (((1, -35.4, 118.6), (103, 80), 'Black strip'), ((1, -35.6, 112.6), (103, 62), 'Glass'), ((1, -33, 120.8), (153, 84), 'White rim'), ((1, -31, 114), (153, 70), 'Camera')):
        a = v.on(pt(*q).get(s.m).p); g = -1 if e[0] < a[0] else 1; P.dot(a); s.ends.append((v, a, n)); P.line([a, e, (e[0] + g * 2.5, e[1])], layer='dim'); P.text(e[0] + g * 3.4, e[1], n, TXT, 'r' if g < 0 else 'l', 'm')
SHEET = dict(id='t-film', title='Front film', all='front film, bought and cut to size', scale=1., bar=(16, 14), items=[Item('draw', f=film),
    view('Front edge, cut', 'right', (128, 72), ['Head shell', 'Face plate', 'Touch screen', 'Camera'], cut='x=1', label='A', clip=(pt(1, -32.5, 116.8), 6.2), scale=2., centres=[], title='Front edge, cut at the camera'), Item('draw2', f=names)])
