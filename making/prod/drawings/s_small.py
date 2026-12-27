from final_base import *
GR, SK, LD, CL, CP = 'Glow ring', 'Deck skin', 'Plug lid', 'Computer clip#1', 'Switch cap'
a56 = math.radians(56); AX = (math.cos(a56), math.sin(a56), 0.); OUTW = (-AX[0], -AX[1], 0.); LOOKC = ((AX[1], -AX[0], 0.), OUTW); CX = cyl(CP, (-35.09, -70.81, 10.8), d=4.6); CH = cyl(CP, (-35, -70.7, 10.8), d=2.8)
VAL = cyl(LD, (31.05, 8.45, 2), d=5.6)
SHEETS = [
 parts_sheet(GR, [
    view('From above', 'top', (100, 190), GR, dims=[hor(ext('-x'), ext('+x'), 'top', 'Ø{}')], centres=[]),
    view('Section', 'front', ('From above', 98), GR, cut='y=0', label='A', mark_in='From above', dims=[across(arc(GR, (0, 0, 5), d=144.6), 'bottom', 'Ø{} inside'), ver(ext('-z'), ext('+z'), 'right', gap=9)]),
    detail('Ring', 'Section', pt(73.2, 0, 4.65), 3.2, 8., (268, 178), label='B', dims=[hor(arc(GR, (0, 0, 5), d=144.6) if False else hit(GR, (60, 0, 5), '+x'), hit(GR, (60, 0, 5), '+x', 1), 'top'), hor(hit(GR, (60, 0, 3.1), '+x'), hit(GR, (60, 0, 3.1), '+x', 1), 'bottom', '{} tongue'), ver(pln(GR, (73.6, 0, 3.5), '-z'), ext('+z'), 'right'), ver(ext('-z'), pln(GR, (73.6, 0, 3.5), '-z'), 'right', gap=9)]),
    words((330, 262), ['Lets the light through: use clear', 'or milky white plastic.', 'The tongue goes down into the', 'groove of the floor.', 'Printed upside down: tongue up.'], title='Notes'),
    view('As it lies on the plate', 'iso', (62, 38), GR, as_printed=True, scale=.25), print_facts((112, 62), GR)], 2/3, bar=(116, 14)),
 parts_sheet(SK, [
    view('From above', 'top', (110, 180), SK, holes=dict(datum=cyl(SK, (0, 0, 18.65), d=83.6), add={2.0: 'above a sound hole'}), centres=[], dims=[hor(ext('-x'), ext('+x'), 'top', 'Ø{}'), dia(arc(SK, (0, 0, 18.65), d=46.6), 'Ø{} inside', ang=-22, out=62),
        note(quad(arc(SK, (0, 0, 18.65), d=50.2), '+y'), 'Notch at the back,\n{} deep, {} wide', [(quad(arc(SK, (0, 0, 18.65), d=46.6), '+x'), quad(arc(SK, (0, 0, 18.65), d=50.2), '+x'), '+x'), (hit(SK, (0, 24.2, 18.65), '-x'), hit(SK, (0, 24.2, 18.65), '+x'), '+x')], ang=70, out=60)]),
    view('Section', 'front', ('From above', 98), SK, cut='y=0', label='A', mark_in='From above', dims=[ver(ext('-z'), ext('+z'), 'right', '{} thick')]),
    hole_table('From above', (238, 262)),
    words((238, 200), ['Only for the looks: a thin dark disc glued on the base body.', 'The notch belongs at the back.'], title='Notes'),
    view('As it lies on the plate', 'iso', (62, 38), SK, as_printed=True, scale=.4), print_facts((112, 62), SK)], 1., bar=(116, 14)),
 parts_sheet(LD, [
    view('Front', 'front', (90, 150), LD, centres=[], dims=[hor(pln(LD, (30.2, 3.5, 5), '-x'), pln(LD, (45.8, 3.5, 5), '+x'), 'top'), ver(ext('-z'), ext('+z')), ver(ext('-z'), pln(LD, (38, -4, 2.4), '+z'), 'right')]),
    view('From above', 'top', ('Front', 225), LD, centres=[], dims=[hor(ext('-x'), ext('+x'), 'top'), ver(ext('-y'), ext('+y')), rad(cyl(LD, (44.95, 8.45, 2), d=5.6), ang=45, out=9), wall(LD, (20, 3.5, 5), '+x')]),
    view('Section', 'right', (196, 'Front'), LD, cut='x=38', label='A', mark_in='From above', centres=[], dims=[hor(pln(LD, (38, -2.3, 4), '-y'), pln(LD, (38, 9.3, 4), '+y'), 'top'), wall(LD, (38, 3.5, -5), '+z')]),
    detail('Snap edge', 'Section', pt(38, 9.2, 6.2), 1.6, 8., (286, 156), label='B', dims=[hor(pln(LD, (38, 9.3, 4), '+y'), quad(cyl(LD, (38, 9.2, 6.3), d=.9), '+y'), 'top', '{} stands out')]),
    words((238, 262), ['Clicks from below into the opening of the floor.', 'It closes the opening for a later arm plug.', 'How firmly the two small edges snap in depends on your printer.'], title='Notes'),
    view('As it lies on the plate', 'iso', (62, 42), LD, as_printed=True, scale=1.), print_facts((112, 62), LD)], 2., bar=(116, 14)),
 parts_sheet('Computer clip', [
    view('Flat side', 'left', (100, 200), CL, title='Flat side', holes=dict(datum=mid(cyl(CL, (-57.4, -21, 107.5), d=4), cyl(CL, (-57.4, .5, 103), d=4))), centres=[], dims=[hor(ext('-y'), ext('+y'), 'top'), ver(ext('-z'), ext('+z')), rad(cyl(CL, (-57.4, -21, 107.5), d=4), ang=45, out=9)]),
    view('Edge', 'top', ('Flat side', 130), CL, turn90=True, centres=[]) if False else view('Edge', ('-z', '-x'), ('Flat side', 140), CL, centres=[], dims=[ver(ext('+x'), ext('-x'), 'right', '{} thick')]),
    hole_table('Flat side', (238, 262)),
    words((238, 215), ['Print two. They hold the computer stack in the head frame, one above, one below.'] if False else ['Print two. They hold the computer stack in the', 'head frame, one above and one below.'], title='Notes'),
    view('As it lies on the plate', 'iso', (62, 38), CL, as_printed=True, scale=.8), print_facts((112, 62), 'Computer clip')], 3., bar=(116, 14)),
 parts_sheet(CP, [
    view('Section', LOOKC, (90, 175), CP, cut=CX, label='A', centres=[], dims=[ver(pln(CP, (-33, -67.7, 10.8), AX), ext(OUTW, CP) if False else off(CX), 'left') if False else hor(quad(CH, '-z'), quad(CH, '+z'), 'bottom', 'Ø{} hole'), hor(quad(CX, '-z'), quad(CX, '+z'), 'top', 'Ø{}'), ver(pln(CP, (-33, -67.7, 10.8), AX), pln(CP, (-37.02, -73.67, 10.8), AX), 'right', '{} deep'), ver(pln(CP, (-33, -67.7, 10.8), AX), ext(OUTW, CP), 'left')]),
    view('Inner end', (AX, '+z'), (180, 175), CP, centres=[], dims=[dia(CH, 'Ø{}', ang=45, out=14)]),
    words((238, 262), ['Goes on the lever of the privacy switch with a drop of glue.', 'Small part: keep it away from small children.', 'The hole is made for a lever of 2.6 to 2.7.'][:2], title='Notes'),
    view('As it lies on the plate', 'iso', (62, 42), CP, as_printed=True, scale=1.5), print_facts((112, 62), CP)], 5., bar=(116, 14))]
