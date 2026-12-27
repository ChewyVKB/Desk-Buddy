from final_base import *
LAB = {'Head shell': 'Head shell', 'Touch screen': 'Touch screen', 'Face plate': 'Face plate', 'Head frame': 'Head frame', 'Tilt yoke': 'Tilt yoke', 'Camera': 'Camera', 'Camera board': 'Camera board', 'Servo#1': 'Motor for turning', 'Servo#2': 'Motor for nodding', 'Neck': 'Neck', 'Slot cover': 'Slot cover', 'Base body': 'Base body', 'Floor': 'Floor', 'Glow ring': 'Glow ring', 'Base board': 'Base board', 'Microphone ring': 'Microphone ring', 'Steel weights': 'Steel weights'}
SHEET = dict(id='o-section', title='Section through the middle', scale=1., items=[
    view('Section', 'right', (166, 172), '*', cut='x=1', label='A', whole=['Screw', 'M3 nut', 'Servo horn', 'Flat-head*', 'Small flat*', 'Heat-set insert', 'Brass standoff'], hide=['Lit area*'], labels=dict(LAB, _x=(52, 286), _y=(66, 268))),
    detail('Front edge', 'Section', pt(1, -30, 116.5), 8, 2.5, (360, 238), label='B', dims=[wall('Head shell', (1, -30, 130), '-z'), hor(ext('-y', 'Head shell'), ext('-y', 'Touch screen'), 'top', '{} glass in front of rim')]),
    detail('Turntable', 'Section', pt(1, -22, 16.6), 5.5, 3., (360, 135), label='C')])
