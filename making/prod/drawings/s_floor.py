from final_base import *
FL = 'Floor'; MID = cyl(FL, (0, 0, 2.9), d=148.2); REG = cyl(FL, (64.58, 9.13, 3), d=2.4); BOT = ext('-z'); W = J['masses']['steel_weights']['stacks']
def pockets(P, s):
    """Inside sizes, places and wall heights of the seven pockets, measured from the pocket's middle to its walls."""
    v = s.views['From above']; rows = []
    for k in W:
        c = np.array(W[k]['box']).mean(0); g = lambda d, z=5.: hit(FL, (c[0], c[1], z), d).get(s.m).p; h = lambda d, i, dx, dy: hit(FL, (c[0] + dx, c[1] + dy, 5.), d).get(s.m).p[i]; T = (-2.5, 0, 2.5); x0, x1, y0, y1 = min(h('-x', 0, 0, t) for t in T), max(h('+x', 0, 0, t) for t in T), min(h('-y', 1, t, 0) for t in T), max(h('+y', 1, t, 0) for t in T)      # the widest of three places: small ribs do not count
        top = np.median([hit(FL, (x, y, 40), '-z').get(s.m).p[2] for x, y in ((x0 - .6, (y0 + y1) / 2), (x1 + .6, (y0 + y1) / 2), ((x0 + x1) / 2, y0 - .6), ((x0 + x1) / 2, y1 + .6))]); base = hit(FL, (c[0], c[1], 40), '-z').get(s.m).p[2]
        rows.append([k, '%.1f' % ((x0 + x1) / 2), '%.1f' % ((y0 + y1) / 2), '%s × %s %s' % (num(x1 - x0), num(y1 - y0), GS), num(top - base), W[k]['pieces']]); P.text(*v.on(((x0 + x1) / 2, (y0 + y1) / 2, 5)), k, TXT, 'c', 'm', bold=True)
        w = next(q for q in J['holes']['floor'] if 'pockets' in q['what'])
        if abs(top - w['wall_top_z'][k]) > .06 or np.hypot((x0 + x1) / 2 - w['centres'][k][0], (y0 + y1) / 2 - w['centres'][k][1]) > .1: P.warn.append('pocket %s: model.json has walls to %s and middle %s, the STEP %.2f and (%.2f, %.2f)' % (k, w['wall_top_z'][k], w['centres'][k], top, (x0 + x1) / 2, (y0 + y1) / 2))
        s.log += [dict(view='pockets', kind='pocket ' + k, value=round(float(q), 3), text=t, picks=['hit']) for q, t in (((x0 + x1) / 2, 'x'), ((y0 + y1) / 2, 'y'), (x1 - x0, 'inside x'), (y1 - y0, 'inside y'), (top - base, 'wall height'))]
    P.table(262, 281, ['Pocket', 'X', 'Y', 'Inside', 'Wall height', 'Weights'], rows, align='crrlrr', title='Pockets for the steel weights')
    P.para(262, 281 - 53, ['X and Y: middle of the pocket from the middle of the floor.', 'Measure one weight first: they are assumed 19 × 12 × 3.', 'The low posts beside f and beside c support the microphone ring.', 'The 3 short slots beside c and b let cool air in under the guard board.'])
SHEETS = [parts_sheet(FL, [
    view('From above', 'top', (118, 186), FL, centres=[], holes=dict(datum=MID, dmax=3, keep=lambda h: not h['near_dn'], first='P'), dims=[hor(ext('-x'), ext('+x'), 'top', 'Ø{}'),
        note(pt(62.6, -3, 3.5), '8 slots, cool air in', ang=-20, out=34), note(pt(40.4, 48.1, 3.5), '4 slots, cool air in', ang=35, out=38), note(pt(54.4, 17.2, 3.5), 'Pocket of the\nheat cut-out, {} wide', [(hit(FL, (54, 17.2, 5), '-y'), hit(FL, (54, 17.2, 5), '+y'))], ang=12, out=40), note(pt(57.1, -35.4, 3.5), '10 slots for sound', ang=-25, out=24), note(pt(38, 3.5, 3.5), 'Opening for a later\narm plug, {} × {}', [(pln(FL, (30, 3.5, 5), '+x'), pln(FL, (46, 3.5, 5), '-x')), (pln(FL, (38, -2.5, 5), '+y'), pln(FL, (38, 9.5, 5), '-y'))], ang=8, out=58),
        note(pt(-61.4, 2, 3.5), 'Cradle for\nthe capa-\ncitor', ang=180, out=21)]),
    view('Section', 'front', ('From above', 96), FL, cut=REG, label='A', mark_in='From above', dims=[ver(BOT, ext('+z'), 'left', gap=8), ver(BOT, pln(FL, (0, 9, 3.5), '+z'), 'right')]),
    detail('Rim', 'Section', pt(-71.6, 9.1, 4.2), 4.6, 3., (262, 128), label='B', dims=[wall(FL, (-71, 9.1, -5), '+z'), wall(FL, (-90, 9.1, 5), '+x')]),
    detail('Regulator screw', 'Section', pt(64.58, 9.1, 3), 4., 3., (324, 128), label='C', dims=[wall(FL, (68, 9.1, -5), '+z')]),
    Item('draw2', f=pockets), hole_table('From above', (262, 204), 'Holes for screws from above'),
    view('As it lies on the plate', 'iso', (62, 38), FL, as_printed=True, scale=.25), print_facts((112, 62), FL)], 2/3, bar=(116, 14)),
  dict(id='p-floor-holes', title='Floor: all holes', part=FL, scale=2/3, items=[
    view('From below', 'bottom', (84, 196), FL, holes=dict(datum=MID, dmax=30, keep=lambda h: h['near_dn'], add={8.6: 'rubber foot', 1.8: 'cool air', 1.5: 'sound'}), centres=[]),
    hole_table('From below', (160, 281), max_rows=26),
    words((160, 112), ['The heads of all countersunk screws must lie level with the underside.', 'The four M3 inserts in C are spare places for a later arm: press them in from above.', 'Angles of the slots are measured from the X arrow.'], title='Notes')])]
