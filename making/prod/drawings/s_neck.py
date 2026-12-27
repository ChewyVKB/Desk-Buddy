from final_base import *
N = 'Neck'; PIV = cyl(N, (-14.2, -12, 76.2), d=3.3); PAN = cyl(N, (0, 0, 18), d=45.6)
SHEET = parts_sheet(N, [
    view('Front', 'front', (140, 145), N, centres=[], dims=[hor(ext('-x'), ext('+x'), 'bottom'), ver(ext('-z'), ext('+z'), 'right'), ver(ext('-z'), pln(N, (0, 0, 45.4), '+z'), 'left'), hor(pln(N, (-14.7, -12, 70), '-x'), pln(N, (-9.5, -5, 66), '+x'), 'top'), hor(pln(N, (-9.5, -5, 66), '+x'), pln(N, (13.7, -3.5, 55), '-x'), 'top'), hor(pln(N, (13.7, -3.5, 55), '-x'), pln(N, (19.7, -3.5, 55), '+x'), 'top')]),
    view('Left', 'left', (52, 'Front'), N, holes=dict(datum=PIV, dmax=6, keep=lambda h: h['c'][0] < 0), centres=[], dims=[hor(ext('-y'), ext('+y'), 'bottom'), ver(ext('-z'), PIV, 'left')]),
    view('Right', 'right', (226, 'Front'), N, holes=dict(datum=PIV, dmax=6, keep=lambda h: h['c'][0] > 0, first='E', add={2.3: 'motor’s hole ' + GS}), centres=[]),
    view('Top', 'top', ('Front', 240), N, holes=dict(datum=PAN, dmax=6, first='F'), centres=[], dims=[dia(PAN, 'Ø{}', ang=250, out=12)]),
    view('Section', 'right', (226, 240), N, cut='x=2', label='A', mark_in='Top', centres=[], dims=[wall(N, (2, -30, 35), '+y'), wall(N, (2, -7, 60), '-z')]),
    hole_table('Left', (278, 281), 'Holes, from the left'), hole_table('Right', (278, 220), 'Hole, from the right'), hole_table('Top', (278, 180), 'Holes, from above'),
    view('As it lies on the plate', 'iso', (62, 42), N, as_printed=True, scale=.4), print_facts((112, 62), N)], .75, bar=(116, 14))
