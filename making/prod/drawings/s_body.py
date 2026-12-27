from final_base import *
BB = 'Base body'; AXIS = cyl(BB, (0, 0, 14), d=5); BOT, TOP = ext('-z'), ext('+z')
PL, PR = cyl(BB, (44.69, 57.93, 11.2), d=7), cyl(BB, (49.29, 54.07, 11.2), d=7); PLUG = mid(PL, PR); SW1, SW2 = cyl(BB, (-33.23, -65.11, 10.8), d=5.4), cyl(BB, (-28.52, -67.31, 10.8), d=5.4); SW = mid(SW1, SW2); LED = cyl(BB, (-22.32, -70.1, 10.8), d=2.1)
WL, WR, WF, WB = quad(cyl(BB, (-8.55, 16.5, 12.05), d=2.1), '+x'), quad(cyl(BB, (8.55, 16.5, 12.05), d=2.1), '-x'), pln(BB, (0, 13, 12.6), '+y'), pln(BB, (0, 20, 12.6), '-y')
SL = next(q for q in J['holes']['base_body'] if 'warm-air slots' in q['what'])
def turned(deg): return ((math.cos(math.radians(deg)), math.sin(math.radians(deg)), 0), '+z')
def side(deg, s=1): return (-s * math.sin(math.radians(deg)), s * math.cos(math.radians(deg)), 0)
SHEET = parts_sheet(BB, [
    view('From above', 'top', (82, 218), BB, smooth=True, centres=[], dims=[hor(ext('-x'), ext('+x'), 'top', 'Ø{}'),
        ang(ln(AXIS, '+x'), ln(AXIS, PLUG), 68), ang(ln(AXIS, '-y'), ln(AXIS, SW), 60)]),
    view('Section', 'front', ('From above', 128), BB, cut='y=0', label='A', mark_in='From above', dims=[ver(BOT, TOP, 'left', gap=4.5), across(arc(BB, (0, 0, 14), d=43)), across(cyl(BB, (0, 0, 14.65), d=19.2), 'bottom'), across(cyl(BB, (0, 0, 14.2), d=52), 'bottom'),
        ver(BOT, pln(BB, (15, 0, 13.1), '+z'), 'right'), ver(BOT, pln(BB, (6, 0, 16.2), '+z'), 'right'), ver(BOT, pln(BB, (38, 0, 18.5), '+z'), 'right')]),
    detail('Rim', 'Section', pt(-69, 0, 13.2), 7.4, 2., (194, 128), label='B', dims=[wall(BB, (-66, 0, 30), '-z'), wall(BB, (-90, 0, 9), '+x')]),
    detail('Turntable seat', 'Section', pt(23, 0, 14.6), 5.6, 3., (252, 128), label='C', dims=[wall(BB, (26.9, 0, 25), '-z'), wall(BB, (24.4, 0, 25), '-z')]),
    view('From below', 'bottom', (212, 218), BB, holes=dict(datum=AXIS, dmax=5.5, add={1.5: 'for sound', 5.0: 'middle of the base'}), centres=[], dims=[
        dia(cyl(BB, (-27.06, -15.62, 15.25), d=3), '3 pins Ø{} for the\nmicrophone ring', ang=205, out=60) if False else note(cyl(BB, (0, 31.25, 15.25), d=3), '3 pins Ø{} for the\nmicrophone ring', [cyl(BB, (0, 31.25, 15.25), d=3)], ang=-22, out=62),
        note(pt(0, 16.5, 12), 'Wire hole {} × {},\n{} behind the middle', [(WL, WR), (WF, WB), (AXIS, mid(WF, WB), '+y')], ang=-150, out=72)]),
    view('Plug opening', turned(50), (302, 137), BB, clip=(PLUG, 9), scale=1., title_y=108, dims=[hor(quad(PL, side(50)), quad(PR, side(50, -1)), 'top'), ver(quad(PL, '-z'), quad(PL, '+z'), 'left'), ver(BOT, PL, 'right')]),
    view('Switch, red light', turned(-115), (356, 137), BB, clip=(mid(SW, off(LED)), 11), scale=1., title_y=108, dims=[hor(quad(SW1, side(-115, -1)), quad(SW2, side(-115)), 'top'), ver(quad(SW1, '-z'), quad(SW1, '+z'), 'left'), dia(LED, 'Ø{}', ang=60, out=14)]),
    hole_table('From below', (284, 281)),
    words((284, 95), ['18 slots for warm air at the back, %s × %s high,' % (num(SL['size'][0]), num(SL['size'][1])), 'every 2.8°, rising 25° toward the inside.', 'Stops under the deck hold speaker, capacitor and', 'thyristor down if they come loose.', 'The wire hole is rounded at both ends.', 'The switch lever points 25° left of the front.'], title='Notes'),
    view('As it lies on the plate', 'iso', (62, 38), BB, as_printed=True, scale=.25), print_facts((112, 62), BB)], .5, bar=(116, 14))
