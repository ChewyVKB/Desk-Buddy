"""What all sheets of the final model share. Numbers come from model.json or are measured from the STEP."""
from blueprints import *
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../../enclosure') + '/'
STEP, PRINT_DIR, OUT = D + 'desk_buddy.step', D + 'print', 'final'
J = json.load(open(D + '3D source/model.json', encoding='utf8'))
INFO = dict(project='Desk Buddy', date='2026-12-27', rev='B', tol='±0.3 mm, usual for home 3D prints', status='Not built or tested yet',
            guess='Assumed: not measured on the real part yet. Measure the real part before you print.')
Q = lambda letter, into, through, side='': dict(letter=letter, into=into, through=through, side=side)
SCREWS = [Q('G', 'Servo horn#1', 'Base body'), Q('L', 'Servo horn#2', 'Tilt yoke, right wall'), Q('H', 'Servo#1', 'Neck, roof (rear two: slot cover too)'), Q('J', 'Servo#2', 'Neck, left cheek'), Q('K', 'Servo#2', 'Neck, right post'),
          Q('D', 'Nylon spacer', '5 V regulator'), Q('C', 'Nylon spacer', 'Floor'), Q('N', 'Touch screen', 'Washer, head frame'), Q('P', 'Face plate', 'Head frame'), Q('Q', 'Head frame', 'USB hub'), Q('R', 'Head frame', 'Head board'), Q('S', 'Head frame', 'Computer clip'),
          Q('E', 'Floor', 'USB-C power board'), Q('F', 'Floor', 'Washer, base board'), Q('U', 'Floor', 'Guard board'), Q('M', 'M3 nut', 'Tilt yoke, ball bearing, neck'), Q('T', 'Heat-set insert', 'Head shell'), Q('A', 'Heat-set insert', 'Floor'), Q('B', 'M3 nut', 'Floor, microphone sound board')]
HATCH = {'Head shell': 45, 'Base body': 45, 'Floor': 135, 'Head frame': 30, 'Neck': 135, 'Tilt yoke': 60, 'Face plate': 120, 'Slot cover': 60, 'Glow ring': 60, 'Deck skin': 45, 'Plug lid': 45, 'Computer clip': 45, 'Switch cap': 45}
STEPNAME = {}; PARTS = {}
SAYS = {'shell': ['Supports only inside: under the block', 'for the two rear screws and at the back wall'], 'body': ['Supports under the whole deck'], 'floor': ['No supports, bridges up to 12 mm'], 'frame': ['Almost no supports: 8 mm²', 'at one small lip'], 'neck': ['Supports: 31 mm², beside the turntable', 'and under one steep slope'], 'yoke': ['No supports, print with a brim'],
        'face': ['Smooth print plate for a glossy front', 'Supports only under the two side rails'], 'cover': ['Supports: 16 mm². Print with a brim'], 'glow': ['No supports'], 'skin': ['No supports, one or two layers'], 'lid': ['No supports'], 'clip': ['No supports'], 'cap': ['No supports, print with a brim']}
DOWN = {'shell': 'the open front', 'body': 'the open bottom', 'floor': 'the bottom', 'frame': 'the flat front', 'neck': 'the turntable', 'yoke': 'the front', 'face': 'the front', 'cover': 'the right side', 'glow': 'the flat top', 'skin': 'the bottom', 'lid': 'the flat outside', 'clip': 'the flat side', 'cap': 'the inner end'}
for p in J['printed_parts']:
    f = os.path.basename(p['file']); k = f[:-4]; col = p['colour'].split(' #')[0]
    PARTS[p['name']] = dict(file=f, copies=p['copies'], grams=p['grams_each'], material_text='%s, %s' % (p['material'], col), made='printed, ' + col, hatch=HATCH[p['name']],
                            print=['On the plate: ' + DOWN[k], '%d walls, %d %% filled, layers of %s mm' % (p['walls'], p['infill_percent'], p['layer_mm'])] + SAYS[k])
BOUGHT = {'Servo': dict(label='Motor XL330-M288-T', hatch=dict(angle=45, gap=1.1)), 'Touch screen': dict(hatch=dict(angle=135, gap=1.2)), 'Steel weights': dict(qty=20, hatch=dict(angle=45, gap=1.6, cross=True)), 'Computer cooler with fan': dict(hatch=dict(angle=150, gap=1.4)),
          'Nylon spacer': dict(label='Nylon spacer M2 × 5'), 'Lit area of the screen': dict(label='Lit area of the screen')}
OUTER = ['Head shell', 'Face plate', 'Touch screen']
HEAD = OUTER + ['Head frame', 'Tilt yoke', 'Lit area*', 'Camera', 'Camera board', 'Computer carrier board', 'Computer module', 'Computer cooler*', 'Computer clip', 'Computer plug', 'USB hub', 'Head board', 'Buzzer', 'Picture plug*', 'USB plug*', 'Touch plug', 'Screen power plug', 'Ball bearing', 'Servo horn#2', 'USB-C plug#1']
GROUPS = {'head': HEAD, 'neck': ['Neck', 'Slot cover', 'Servo'], 'small': ['Screw', 'M3 nut', 'Heat-set insert', 'Flat-head*', 'Small flat*', 'M2.5 washer', 'Nylon spacer'],
          'outside': OUTER + ['Lit area*', 'Camera', 'Neck', 'Slot cover', 'Tilt yoke', 'Base body', 'Floor', 'Plug lid', 'Glow ring', 'Deck skin', 'Privacy switch', 'Switch cap', 'Rubber foot']}
MOTIONS = [dict(name='pan', axis=cyl('Servo horn#1', (0, 0, 17), d=16), about='+z', limits=tuple(J['movement']['pan_limits']), parts=['head', 'neck']),
           dict(name='tilt', axis=cyl('Ball bearing', (-18, -12, 76.2), d=10), about='-x', limits=tuple(J['movement']['tilt_limits']), parts=['head'])]
for n, p in BOUGHT.items(): PARTS.setdefault(n, dict(made='bought', **p))
def parts_sheet(part, items, scale, **k):
    """Common frame of a printed part's sheet."""
    return dict(id='p-' + PARTS[part]['file'][:-4], title=part, part=part, scale=scale, items=items, **k)
def dot(*L): return '\n'.join(L)
from bp_draw import CEN, HID, PHA
def film_dxf():
    """Lines and arcs of the cutting file for the film: returns the outline as one point list, its width, height and corner radius."""
    t = open(D + 'front-film.dxf').read().split('\n'); g = [(t[i].strip(), t[i + 1].strip()) for i in range(0, len(t) - 1, 2)]; E = []; i = 0
    while i < len(g):
        if g[i][0] == '0' and g[i][1] in ('LINE', 'ARC'):
            d = {}; k = i + 1
            while k < len(g) and g[k][0] != '0': d[g[k][0]] = g[k][1]; k += 1
            E.append((g[i][1], {a: float(b) for a, b in d.items() if a != '8'})); i = k
        else: i += 1
    P = []; R = []
    for k, d in E:
        if k == 'LINE': P.append(np.array([(d['10'], d['20']), (d['11'], d['21'])]))
        else: a = np.radians(np.linspace(d['50'], d['51'], 40)); P.append(np.stack([d['10'] + d['40'] * np.cos(a), d['20'] + d['40'] * np.sin(a)], 1)); R.append(d['40'])
    q = np.concatenate(P); w, h = np.ptp(q, axis=0); return P, w, h, R[0]
def flat_dim(P, a, b, off, t, size=TXT):
    """Size line beside a flat drawing, a and b on paper; off = distance to the left of a -> b."""
    a, b = np.array(a, float), np.array(b, float); u = (b - a) / np.hypot(*(b - a)); n = np.array([-u[1], u[0]]); s = np.sign(off); q, z = a + n * off, b + n * off
    for f, g in ((a, q), (b, z)): P.line([f + n * s, g + n * s * 1.8])
    w = tw(t, size); L = np.hypot(*(b - a)); ang = math.degrees(math.atan2(u[1], u[0])); ang = (ang + 90) % 180 - 90 if abs(ang) != 90 else 90; m = np.array([-math.sin(math.radians(ang)), math.cos(math.radians(ang))])
    if L > w + 8: P.line([q, z]); P.arrow(q, -u); P.arrow(z, u); c = (q + z) / 2 + m; P.text(*c, t, size, 'c', 'b', ang)
    else: P.line([q - u * 6.5, z + u * (4.4 + w)]); P.arrow(q, u); P.arrow(z, -u); c = z + u * (4 + w / 2) + m; P.text(*c, t, size, 'c', 'b', ang)
def round_rect(c, w, h, r, k=1.): q = np.linspace(0, math.pi / 2, 30); return np.concatenate([np.stack([c[0] + k * (sx * (w / 2 - r) + r * np.cos(q + a)), c[1] + k * (sy * (h / 2 - r) + r * np.sin(q + a))], 1) for sx, sy, a in ((1, 1, 0), (-1, 1, math.pi / 2), (-1, -1, math.pi), (1, -1, 1.5 * math.pi))])
