from final_base import *
FR, FL = 'Head frame', 'Floor'; LINES = {}
def page(P, s):
    m = s.m; K = F; at = lambda x, y: np.array([x, y], float) * K; chk = lambda n, a, b, tol=.06: abs(a - b) > tol and P.warn.append('1:1 page, %s: %.3f, model.json %.3f' % (n, a, b)); lg = lambda k, v, src: s.log.append(dict(view='1:1', kind=k, value=round(float(v), 4), text=num(v), picks=[src]))
    # film, glass and posts, all round the middle of the screen, seen from the front
    c = at(92, 150); E, w, h, r = film_dxf(); [P.line(c + q * K, .4, layer='obj') for q in E]; lg('film width', w, 'dxf'); lg('film height', h, 'dxf'); chk('film', w, J['film']['size'][0]); chk('film', h, J['film']['size'][1])
    a, b = cyl(FR, (56.9, -26.3, 45.8), d=26).get(m).p, cyl(FR, (-56.9, -26.3, 106.6), d=26).get(m).p; o = (a + b) / 2; g = m.byid[m.ids('Touch screen')[0]].bbox; gw, gh = g[1][0] - g[0][0], g[1][2] - g[0][2]; gc = c + np.array([(g[0][0] + g[1][0]) / 2 - o[0], (g[0][2] + g[1][2]) / 2 - o[2]]) * K; gr = [f['r'] for f in m.byid[m.ids('Touch screen')[0]].faces if f['type'] == 'cyl' and abs(f['ax'][1]) > .99 and 3.5 < f['r'] < 4.5]; P.line(round_rect(gc, gw, gh, gr[0] if gr else 4., K), .25, PHA, 0., close=True, layer='obj'); lg('glass width', gw, 'Touch screen'); lg('glass height', gh, 'Touch screen')
    H = [h for h in find_holes(m.byid[FR], '+y', 6) if abs(h['d'] - 4.6) < .01]; want = next(q for q in J['holes']['head_frame_in_head_frame_xz'] if 'posts' in q['what']); L = [(h['c'][0] - o[0], h['c'][2] - o[2]) for h in H]
    if len(L) != 6: P.warn.append('1:1 page: %d post holes' % len(L))
    for q in want['at']:
        if min(np.hypot(x - q[0], y - q[1]) for x, y in L) > .12: P.warn.append('1:1 page: post %s is not in the STEP' % q)
    for x, y in L: q = c + np.array([x, y]) * K; P.arc(q, 2.3 * K, w=.3, layer='obj'); P.line([q - [5, 0], q + [5, 0]], .15); P.line([q - [0, 5], q + [0, 5]], .15); lg('post x', x, 'Head frame'); lg('post y', y, 'Head frame')
    for x, y in want['left_empty']: q = c + np.array([x, y]) * K; P.arc(q, 2.3 * K, w=.2, dash=(1.4, 1), layer='obj'); P.line([q - [5, 0], q + [5, 0]], .15); P.line([q - [0, 5], q + [0, 5]], .15)
    P.text(c[0], c[1] - 1, 'Screen, glass up: its eight posts must stand in the circles ' + GS, TXT, 'c', 'm'); P.text(c[0], c[1] - 8, 'solid circle: gets a screw      dashed circle: post stays empty', SMALL, 'c', 'm'); P.text(c[0], c[1] + gh / 2 * K - 6.5, 'top of the robot’s face', SMALL, 'c', 'm'); P.text(c[0] - 20, c[1] + (gh / 2 + h / 2) / 2 * K, 'solid outline: front film      dash-dot outline: glass of the screen', SMALL, 'c', 'm') 
    # rulers
    def ruler(a, u, v):
        a, u, v = at(*a), np.array(u, float), np.array(v, float); P.line([a, a + u * 100 * K], .3)
        for i in range(101): z = 7 if i % 50 == 0 else 5 if i % 10 == 0 else 3.4 if i % 5 == 0 else 2.2; P.line([a + u * i * K, a + u * i * K + v * z], .28 if i % 10 == 0 else .15)
        for i in range(0, 101, 10): q = a + u * i * K - v * 1.8; P.text(*q, str(i), SMALL, 'c' if u[0] else 'l', 't' if u[0] else 'm')
    ruler((24, 94), (1, 0), (0, 1)); ruler((272, 92), (0, 1), (-1, 0)); P.text(*at(24, 88.2), '100 mm: measure this ruler and the one on the right first', TXT, 'l', 't', bold=True)
    # steel weight
    i = m.byid[m.ids('Steel weights')[0]].bbox; ww, wd = i[1][0] - i[0][0], i[1][1] - i[0][1]; chk('weight', ww, J['masses']['steel_weights']['piece_size'][0]); chk('weight', wd, J['masses']['steel_weights']['piece_size'][1]); th = J['masses']['steel_weights']['piece_size'][2]
    for (x, y), w2, h2 in (((184, 184), ww, wd), ((184, 171), ww, th)): q = at(x, y); P.line([q + np.array(v) * K for v in ((-w2 / 2, -h2 / 2), (w2 / 2, -h2 / 2), (w2 / 2, h2 / 2), (-w2 / 2, h2 / 2))], .4, close=True, layer='obj')
    lg('weight', ww, 'Steel weights'); lg('weight', wd, 'Steel weights'); P.para(*at(198, 191), ['One steel weight ' + GS, '%s × %s, below it on edge: %s thick.' % (num(ww), num(wd), num(th)), 'It must not be larger than this.'], title=None)
    # regulator
    R = [h['c'] for h in find_holes(m.byid[FL], '+z', 6) if abs(h['d'] - 2.4) < .01]; rb = [17.8, 20.3]; e = abs(R[0] - R[1]); L = np.hypot(e[0], e[1]); lg('regulator hole distance', L, 'Floor'); chk('regulator holes', L, math.hypot(13.46, 16.0)); q = at(184, 148); P.line(round_rect(q, *rb, .6, K), .4, close=True, layer='obj')
    for sx in (1, -1): z = q + np.array([sx * 6.73, sx * 8.0]) * K; P.arc(z, 1.1 * K, w=.3, layer='obj'); P.line([z - [4, 0], z + [4, 0]], .15); P.line([z - [0, 4], z + [0, 4]], .15)
    P.para(*at(198, 157), ['5 V regulator, from above', '17.8 × 20.3, holes 13.46 × 16.0 apart,', 'only in two opposite corners.', 'Its wire holes face the back.'])
    # USB hub
    U = [h['c'] for h in find_holes(m.byid[FR], '+y', 6) if abs(h['d'] - 2.1) < .01]; U = np.array(U)[:, [0, 2]]; sz = m.byid[m.ids('USB hub')[0]].bbox; bw, bh = sz[1][0] - sz[0][0], sz[1][2] - sz[0][2]; bc = np.array([(sz[0][0] + sz[1][0]) / 2, (sz[0][2] + sz[1][2]) / 2]); q = at(184, 114); P.line(round_rect(q, bw, bh, .6, K), .4, close=True, layer='obj')
    for z in U: v = q + (z - bc) * [-1, 1] * K; P.arc(v, 1.25 * K, w=.3, layer='obj'); P.line([v - [4, 0], v + [4, 0]], .15); P.line([v - [0, 4], v + [0, 4]], .15)
    dx, dz = np.ptp(U, axis=0); lg('hub holes x', dx, 'Head frame'); lg('hub holes z', dz, 'Head frame'); P.para(*at(198, 122), ['USB hub, from behind', '%s × %s, holes %s × %s apart' % (num(bw), num(bh), num(dx), num(dz))])
    P.para(*at(24, 78), ['Print this page at 100 %. In the print window choose “Actual size”, not “Fit”.', 'Measure both rulers. If one is not 100 mm long, the scale is wrong: do not use the page.', 'Then lay the real parts on their outlines. If one does not match, change the 3D model before you print.', 'On US Letter paper the outer frame is cut off, the outlines and rulers are not.'], title='How to use this page')
SHEET = dict(id='t-true', title='True-size check page, 1:1', all='print at 100 %, measure the 100 mm rulers first', scale=1., bar=None, items=[Item('draw', f=page)])
