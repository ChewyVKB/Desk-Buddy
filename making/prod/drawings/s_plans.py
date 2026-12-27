from final_base import *
W = J['masses']['steel_weights']; NAMES = 'abcefgh'
def stack_id(m, k):
    """The STEP piece that is stack k, found by its place in model.json."""
    c = np.array(W['stacks'][k]['box']).mean(0); I = [m.byid[i] for i in m.ids('Steel weights')]; i = min(I, key=lambda i: np.linalg.norm(i.bbox.mean(0) - c)); return i
def stacks(P, s):
    v = s.views['Floor from above']; rows = []
    for k in NAMES:
        i = stack_id(s.m, k); b = i.bbox; q = np.array(W['stacks'][k]['box']); n = W['stacks'][k]['pieces']
        if np.abs(b - q).max() > .06: P.warn.append('stack %s is not where model.json has it' % k)
        if abs((b[1] - b[0]).prod() / (19 * 12 * 3) - n) > .01: P.warn.append('stack %s: %d pieces do not fill its box' % (k, n))
        c = v.on(b.mean(0)); P.text(*c, k + ('' if k == 'e' else ' %d×' % n), TXT, 'c', 'm', bold=True); s.log.append(dict(view=v.name, kind='weights', value=n, text=k, picks=[i.id]))
LAB = {'Base board': 'Base board (soldered)', 'Guard board': 'Guard board (soldered)', 'Thyristor': 'Thyristor, on the cut-out', 'Fuse in the wire#1': 'Fuse F3, 3 A', 'Fuse in the wire#2': 'Fuse F4, 4 A', 'Fuse in the wire#3': 'Fuse F5, 0.5 A', '5 V regulator': '5 V regulator', 'USB-C power board': 'USB-C power board', 'Microphone sound board': 'Microphone board', 'Speaker': 'Speaker', 'Light ring capacitor': 'Light ring capacitor', 'Light strip': 'Light strip, 70 lights', 'Privacy switch': 'Privacy switch', 'Plug lid': 'Lid for a later arm plug'}
SHEETS = [
 dict(id='t-base', title='Base: where the bought parts sit', all='base', scale=.8, items=[
   view('Floor from above', 'top', (149, 160), ['Floor', 'Glow ring', 'Plug lid', 'Base board', 'Guard board', 'Thyristor', 'Heat cut-out', 'Fuse in the wire', '5 V regulator', 'USB-C power board', 'Microphone sound board', 'Speaker', 'Light ring capacitor', 'Light strip', 'Privacy switch', 'Switch cap', 'Steel weights', 'M2.5 washer#7', 'M2.5 washer#8', 'M3 nut', 'USB-C plug#2', 'screws:DEFU'], centres=[], labels=dict(LAB, _x=(62, 262), _y=(150, 262), _step=9)),
   Item('draw2', f=stacks),
   table((262, 142), ['Stack', 'Pieces', 'Inside of pocket ' + GS, 'Stack may be'], [[k, W['stacks'][k]['pieces'], '%s × %s' % ((19.6, 6.6) if k == 'e' else (19.6, 12.6)), h] for k, h in zip(NAMES, ('8.4 high', '8.4 high', '8.4 high', 'on edge', 'about 13 high', 'about 13 high', 'about 13 high'))], title='Steel weights: 20 pieces of 5 g in 7 pockets', align='crll'),
   words((18, 44), ['The front of the robot is at the bottom.', 'The microphone ring is not shown: it sits higher, on three pins under the deck of the base body.', 'Weights: 19 × 12 × 3 each ' + GS])])]
