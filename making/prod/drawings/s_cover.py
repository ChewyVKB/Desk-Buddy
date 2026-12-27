from final_base import *
C = 'Slot cover'; H1 = cyl(C, (-7.5, 8, 46.2), d=2.4); OUT_, IN_ = cyl(C, (2, -12, 76.2), d=84.4), cyl(C, (2, -12, 76.2), d=81.2)
SHEET = parts_sheet(C, [
    view('Front', 'front', (75, 140), C, centres=[], dims=[ver(ext('-z'), ext('+z')), hor(pln(C, (-16.6, 16, 47), '+x'), pln(C, (-9.4, 16, 47), '-x'), 'bottom', '{} for the wires')]),
    view('Top', 'top', ('Front', 225), C, holes=dict(datum=PANX if False else vtx(C, (24.6, 5, 47))), centres=[], dims=[hor(ext('-x'), ext('+x'), 'top'), ver(ext('-y'), ext('+y'))]),
    view('Right', 'right', (168, 'Front'), C, centres=[], dims=[hor(ext('-y'), ext('+y'), 'bottom')]),
    view('Section', 'right', (168, 225), C, cut='x=5', label='A', mark_in='Top', centres=[], dims=[wall(C, (5, 9, 60), '-z')]),
    hole_table('Top', (238, 281)),
    words((238, 235), ['The curve follows the tilting head shell: outside R42.2, inside R40.6,', 'round the tilt axis.'], title='Notes'),
    view('As it lies on the plate', 'iso', (62, 42), C, as_printed=True, scale=.6), print_facts((112, 62), C)], 1., bar=(116, 14))
