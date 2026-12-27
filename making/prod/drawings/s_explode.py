from final_base import *
H = 350
APART = {'Rubber foot': (0, 0, -22), 'Plug lid': (0, 0, -24), 'Light strip': (0, 0, 22), 'Steel weights': (0, 0, 34), 'Speaker': (0, 0, 34), '5 V regulator': (0, 0, 34), 'USB-C power board': (0, 0, 34), 'Base board': (0, 0, 34), 'Guard board': (0, 0, 34), 'Thyristor': (0, 0, 44), 'Heat cut-out': (0, 0, 34), 'Fuse in the wire': (0, 0, 34), 'Light ring capacitor': (0, 0, 34), 'Microphone sound board': (0, 0, 34), 'Glow ring': (0, 0, 62), 'Microphone ring': (-108, -108, 130), 'Privacy switch': (-12, -26, 88), 'Switch cap': (-30, -64, 96),
         'Base body': (0, 0, 96), 'Slippery tape ring': (0, 0, 108), 'Deck skin': (0, 0, 122), 'Servo#1': (62, 0, 168), 'Neck': (0, 0, 176), 'Slot cover': (0, 78, 190), 'Servo#2': (80, 0, 205), 'Ball bearing': (-34, -24, 140), 'Tilt yoke': (24, 0, 236),
         'Head frame': (0, 0, H), 'Computer carrier board': (-62, 0, H), 'Computer module': (-80, 0, H), 'Computer cooler with fan': (-104, 0, H), 'Computer clip': (-128, 0, H), 'Computer plug': (-40, 0, H + 6), 'Picture plug at the computer': (-52, 40, H + 8), 'USB plug at the computer': (-52, 40, H - 8), 'Head shell': (0, 175, H), 'Camera board': (0, -8, H + 40), 'Camera': (0, -74, H + 34), 'USB hub': (30, 48, H), 'Head board': (52, 10, H), 'Buzzer': (18, 34, H - 20), 'Picture plug at the screen': (0, -50, H + 34),
         'Touch plug': (0, -48, H), 'Screen power plug': (0, -50, H + 34), 'Touch screen': (0, -104, H), 'Face plate': (0, -160, H), 'USB-C plug#1': (22, 10, H + 40), 'USB-C plug#2': (24, 0, 34), 'Servo horn#1': (0, 0, 146), 'Servo horn#2': (108, 0, 205)}
SMALLS = ['small', 'Lit area*']
PRINTED = [n for n in PARTS if PARTS[n].get('file')]
ALL = ['Base body', 'Floor', 'Glow ring', 'Plug lid', 'Deck skin', 'Neck', 'Slot cover', 'Tilt yoke', 'Head frame', 'Head shell', 'Face plate', 'Computer clip', 'Switch cap',
       'Servo', 'Servo horn', 'Ball bearing', 'Slippery tape ring', 'Rubber foot', 'Steel weights', 'Speaker', 'Microphone ring', 'Microphone sound board', 'USB-C power board', '5 V regulator', 'Base board', 'Guard board', 'Thyristor', 'Heat cut-out', 'Fuse in the wire', 'Light strip', 'Light ring capacitor', 'Privacy switch',
       'Touch screen', 'Camera', 'Camera board', 'Computer module', 'Computer carrier board', 'Computer cooler with fan', 'USB hub', 'Head board', 'Buzzer', 'Computer plug', 'Picture plug at the computer', 'Picture plug at the screen', 'USB plug at the computer', 'USB-C plug', 'Touch plug', 'Screen power plug']
SHEET = dict(id='o-exploded', title='All parts pulled apart', scale=1/3, scale_text='1:3, slanted view', bar=None, items=[
    view('Exploded', 'iso', (126, 150), '*', hide=SMALLS, title='-', w=.25, shift=APART, balloons=dict({n: i + 1 for i, n in enumerate(ALL)}, _x=(40, 232), _y=(62, 274), _step=8.8)),
    parts_table((250, 281), ALL[:13], 'Printed parts', columns=('no', 'label', 'qty', 'file')),
    parts_table((250, 193), ALL[13:], 'Bought parts', split=23, columns=('no', 'label', 'qty'), start=13),
    ])
