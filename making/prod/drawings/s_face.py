from final_base import *
FP = 'Face plate'; MIDP = mid(cyl(FP, (59.2, -31, 43.45), d=21.4), cyl(FP, (-59.2, -31, 108.95), d=21.4)); CAM = cyl(FP, (1, -35.4, 115.6), d=4.4)
Y0 = ext('-y'); G1, G2 = pln(FP, (0, -35.4, 38.62), '+z'), pln(FP, (36, -35.4, 113.78), '-z')
SHEET = parts_sheet(FP, [
    view('Front', 'front', (90, 222), FP, centres=[], dims=[hor(ext('-x'), ext('+x'), 'top'), ver(ext('-z'), ext('+z')), ver(G1, G2, 'right', '{} for the glass'), rad(cyl(FP, (59.2, -35.4, 43.45), d=22), ang=-45, out=8),
        note(quad(CAM, '-z'), 'Camera hole Ø{},\n{} right of centre,\n{} above it', [CAM, (MIDP, CAM, '+x'), (MIDP, CAM, '+z')], ang=-75, out=22)]),
    view('Section', 'right', (214, 'Front'), FP, cut=CAM, label='A', mark_in='Front', dims=[hor(Y0, ext('+y'), 'top'), hor(Y0, pln(FP, (0, -34.3, 35.5), '+y'), 'bottom'), ver(ext('-z'), G1, 'right', '{} strip'), ver(G2, ext('+z'), 'right', '{} strip')]),
    view('Back', 'back', (320, 'Front'), FP, holes=dict(datum=MIDP, dmax=6, add={4.4: 'camera'}), centres=[], dims=[hor(pln(FP, (5.45, -31, 116.7), '-x'), pln(FP, (-3.45, -31, 116.7), '+x'), 'top', '{} camera ' + GS), hor(pln(FP, (-26.25, -31, 116.7), '-x'), pln(FP, (-39.25, -31, 116.7), '+x'), 'top', '{} plug'), hor(pln(FP, (69.7, -31, 76), '+x'), pln(FP, (65.1, -31, 76), '-x'), 'bottom', '{} rail')]),
    detail('Camera', 'Section', pt(1, -32, 116.8), 5.5, 2., (214, 130), label='B', dims=[wall(FP, (1, -45, 118.6), '+y')]),
    hole_table('Back', (262, 152)),
    words((18, 150), ['The front must be smooth: print it on a smooth plate.', 'The glass of the screen lies between the two strips, level with them.', 'One clear film covers strips and glass (see “Front film”).'], title='Notes'),
    view('As it lies on the plate', 'iso', (62, 42), FP, as_printed=True, scale=.25), print_facts((112, 62), FP)], .5, bar=(116, 14))
