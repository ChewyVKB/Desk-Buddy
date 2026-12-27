from final_base import *
P0 = 'Head shell'; C0 = mid(cyl(P0, (0, 44.5, 89.2), d=2.4), cyl(P0, (0, 44.5, 63.2), d=2.4))
IN = lambda n, p: pln(P0, p, n)
slot = lambda x: (cyl(P0, (x, -16, 33), d=2.6), cyl(P0, (x, 8, 36), d=2.6))
SHEET = parts_sheet(P0, [
    view('Front', 'front', (80, 229), P0, title='Front, open side', centres=[], dims=[hor(ext('-x'), ext('+x'), 'top'), ver(ext('-z'), ext('+z')), hor(IN('+x', (-70.4, -30, 76)), IN('-x', (70.4, -30, 76)), 'bottom', '{} inside'), ver(IN('+z', (0, -30, 32.25)), IN('-z', (0, -30, 120.15)), 'right', '{} inside'), note(pt(67.12, -36, 35.53), 'R{} inside', [('r', arc(P0, (59.2, -36, 43.45), d=22.4))], ang=120, out=6)]),
    view('Section', 'right', (196, 'Front'), P0, cut=cyl(P0, (5.5, 32, 99), d=3.4), label='A', mark_in='Front', dims=[hor(ext('-y'), ext('+y'), 'top'),
        ver(cyl(P0, (5.5, 32, 99), d=3.4), C0, 'right'), hor(ext('-y'), IN('-y', (5.5, 31.2, 99)), 'bottom'), wall(P0, (5.5, 5, 130), '-z'), wall(P0, (5.5, 55, 70), '-y')]),
    view('Back', 'back', (326, 'Front'), P0, holes=dict(datum=C0, dmax=40, add={2.4: 'warm air out'}), centres=[]),
    view('Bottom', 'bottom', ('Front', 121), P0, centres=[], dims=[hor(IN('+x', (-25.6, 5, 41)), IN('-x', (25.6, 5, 41)), 'bottom', '{} for the neck'), ver(ext('-y'), IN('+y', (0, -27.7, 31.6)), 'right'),
        note(quad(slot(-35)[1], '+y'), '5 slots {} × {},\nevery {}, cool air in', [slot(-47)[0], (quad(slot(-47)[0], '-y'), quad(slot(-47)[1], '+y'), '+y'), (slot(-47)[0], slot(-41)[0], '+x')], ang=-12, out=78)]),
    detail('Rim', 'Section', pt(5.5, -29.5, 119), 9, 2., (222, 122), label='B', dims=[wall(P0, (5.5, -31, 130), '-z'), wall(P0, (5.5, -35.95, 130), '-z')]),
    hole_table('Back', (262, 176)),
    view('As it lies on the plate', 'iso', (62, 40), P0, as_printed=True, scale=.25), print_facts((112, 62), P0)], .5, bar=(116, 14))
