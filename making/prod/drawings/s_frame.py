from final_base import *
FR = 'Head frame'; MIDP = mid(cyl(FR, (56.9, -26.3, 45.8), d=26), cyl(FR, (-56.9, -26.3, 106.6), d=26)); FRONT = pln(FR, (0, -27.8, 76.2), '-y')
SHEET = parts_sheet(FR, [
    view('Front', 'front', (130, 233), FR, title='Front, flat side', centres=[], dims=[ver(ext('-z'), ext('+z'), 'right')]),
    view('Left', 'left', (38, 'Front'), FR, holes=dict(datum=FRONT, dmax=4, first='F', keep=lambda h: h['c'][0] < 0), centres=[]),
    view('Right', 'right', (222, 'Front'), FR, holes=dict(datum=FRONT, dmax=4, first='E', keep=lambda h: h['c'][0] > 0), centres=[], dims=[hor(ext('-y'), ext('+y'), 'top')]),
    view('Back', 'back', (334, 'Front'), FR, holes=dict(datum=MIDP, dmax=6, add={4.6: 'screen’s posts ' + GS}), centres=[], dims=[hor(ext('-x'), ext('+x'), 'top'), rad(cyl(FR, (56.9, -26.3, 106.6), d=26), ang=135, out=6)]),
    view('Section', 'right', (38, 140), FR, cut=cyl(FR, (5.5, 27.5, 99), d=4), label='A', mark_in='Front', centres=[], dims=[hor(FRONT, pln(FR, (0, -24.8, 60), '+y'), 'bottom'), ver(MIDP, cyl(FR, (5.5, 27.5, 99), d=4), 'right')]),
    view('Bottom', 'bottom', ('Front', 157), FR, centres=[], dims=[hor(pln(FR, (-16.9, -10, 96), '-x'), pln(FR, (18.3, 5, 96), '+x'), 'bottom', '{} tongue')]),
    hole_table('Back', (194, 188), 'Holes, from behind', max_rows=30), hole_table('Left', (74, 118), 'Holes, from the left'), hole_table('Right', (74, 72), 'Holes, from the right'),
    print_facts((344, 186), FR), view('As it lies on the plate', 'iso', (375, 104), FR, as_printed=True, scale=.25)], .5, bar=(16, 14))
