from final_base import *
Y = 'Tilt yoke'; TILT = cyl(Y, (19.15, -12, 76.2), d=6)
SHEET = parts_sheet(Y, [
    view('Front', 'front', (130, 150), Y, centres=[], dims=[hor(ext('-x'), ext('+x'), 'top'), ver(ext('-z'), ext('+z'), 'right'), hor(pln(Y, (-15.2, -12, 80), '+x'), pln(Y, (16.5, -5, 78), '-x'), 'bottom'), hor(ext('-x'), pln(Y, (-15.2, -12, 80), '+x'), 'bottom'), hor(pln(Y, (16.5, -5, 78), '-x'), ext('+x'), 'bottom')]),
    view('Left', 'left', (50, 'Front'), Y, holes=dict(datum=TILT, dmax=11, keep=lambda h: h['c'][0] < 0, first='C', add={7.0: 'bearing seat, press fit'}), centres=[]),
    view('Right', 'right', (216, 'Front'), Y, holes=dict(datum=TILT, dmax=11, keep=lambda h: h['c'][0] > 0, add={6.0: 'middle of the motor horn'}), centres=[], dims=[hor(ext('-y'), ext('+y'), 'top'), ver(TILT, ext('+z'), 'right')]),
    view('Top', 'top', ('Front', 234), Y, centres=[], dims=[ver(ext('-y'), ext('+y'), 'right')]),
    view('Section', 'front', (216, 234), Y, cut=TILT, label='A', mark_in='Top', centres=[], dims=[hor(pln(Y, (-17.2, -12, 96), '+x'), pln(Y, (18.6, 5, 96), '-x'), 'top', '{} inside'), ver(pln(Y, (0, 5, 94.4), '+z'), pln(Y, (16.7, 5, 98.1), '-z'), 'right'), ver(pln(Y, (0, 5, 91.2), '-z'), pln(Y, (0, 5, 94.4), '+z'), 'left', gap=0)]),
    hole_table('Right', (278, 281), 'Holes, from the right'), hole_table('Left', (278, 222), 'Hole, from the left'),
    words((278, 185), ['Press the ball bearing 623ZZ in from the inside.', 'How tight it sits depends on your printer: test it first.', 'The two rails take the tongue of the head frame.'], title='Notes'),
    view('As it lies on the plate', 'iso', (62, 42), Y, as_printed=True, scale=.5), print_facts((112, 62), Y)], .75, bar=(116, 14))
