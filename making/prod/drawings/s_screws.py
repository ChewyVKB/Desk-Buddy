from final_base import *
def nuts(at, rows): return table(at, ['Pieces', 'Also needed', 'Where'], rows, align='rll')
SIDES = ['Left and right are meant as seen from the front of the robot.', '“Thread in” is how much of the thread sits in the part that holds it, in mm.']
SHEETS = [
 dict(id='s-base', title='Screws, 1 of 3: base', all='base', scale=.5, bar=None, items=[
   view('Closed base from below', 'bottom', (76, 214), ['Base body', 'Floor', 'Plug lid', 'Rubber foot', 'Switch cap', 'screws:ABC'], screws='ABC', centres=[]),
   view('Floor from above, body off', 'top', (202, 214), ['Floor', 'Glow ring', 'USB-C power board', 'Base board', 'Guard board', 'Thyristor', '5 V regulator', 'Microphone sound board', 'M2.5 washer#7', 'M2.5 washer#8', 'M3 nut', 'screws:DEFU'], screws='DEFU', centres=[]),
   view('Body from below, floor off', 'bottom', (328, 214), ['Base body', 'Servo horn#1', 'screws:G'], screws='G', centres=[]),
   screw_table((18, 143), 'ABCDEFGU'),
   nuts((18, 77), [['8', 'M3 heat-set inserts 5.7 long', '4 in the base body for A, 4 in the floor (spare, for a later arm)'], ['4', 'M3 nuts', 'on top of the microphone board, for B'], ['2', 'M2.5 washers', 'under the heads of F'], ['2', 'Nylon spacers M2 × 5, thread inside', 'between floor and regulator, for C and D']]),
   words((18, 32), SIDES + ['C and D: finger tight plus a quarter turn, no more. The spacers are nylon.'])]),
 dict(id='s-neck', title='Screws, 2 of 3: neck', all='neck', scale=2/3, bar=None, items=[
   view('Neck from above', 'top', (70, 236), ['Neck', 'Slot cover', 'Servo#1', 'screws:H'], screws='H', centres=[]),
   view('From the left, yoke off', 'left', (160, 229), ['Neck', 'Slot cover', 'Servo', 'screws:J'], screws='J', centres=[]),
   view('From the left, yoke on', 'left', (252, 'From the left, yoke off'), ['Neck', 'Slot cover', 'Servo', 'Tilt yoke', 'Ball bearing', 'screws:M'], screws='M', centres=[]),
   view('From the right, yoke on', 'right', (346, 'From the left, yoke off'), ['Neck', 'Slot cover', 'Servo', 'Tilt yoke', 'Ball bearing', 'Servo horn#2', 'screws:KL'], screws='KL', centres=[]),
   screw_table((18, 150), 'HJKLM'),
   nuts((18, 98), [['1', 'M3 nut', 'in the pocket of the neck’s left cheek, for M: put it in before the motor'], ['1', 'Ball bearing 623ZZ', 'in the left wall of the yoke, M goes through it']]),
   words((18, 62), SIDES + ['H: the two rear screws also hold the slot cover.', 'J, K and H: how deep the motor’s own screw holes are is assumed. ' + GS, 'K: that this hole at the motor’s front is free is assumed too. ' + GS])]),
 dict(id='s-head', title='Screws, 3 of 3: head', all='head', scale=.5, bar=None, items=[
   view('Head from behind, shell and computer off', 'back', (76, 233), ['Face plate', 'Touch screen', 'Head frame', 'USB hub', 'M2.5 washer#1', 'M2.5 washer#2', 'M2.5 washer#3', 'M2.5 washer#4', 'M2.5 washer#5', 'M2.5 washer#6', 'screws:NPQ'], screws='NPQ', centres=[]),
   view('From the right, shell off', 'right', (180, 'Head from behind, shell and computer off'), ['Face plate', 'Touch screen', 'Head frame', 'Head board', 'screws:R'], screws='R', centres=[]),
   view('From the left, shell off', 'left', (256, 'Head from behind, shell and computer off'), ['Face plate', 'Touch screen', 'Head frame', 'Computer carrier board', 'Computer module', 'Computer cooler*', 'Computer clip', 'screws:S'], screws='S', centres=[]),
   view('Closed head from behind', 'back', (346, 'Head from behind, shell and computer off'), ['Head shell', 'screws:T'], screws='T', centres=[]),
   screw_table((18, 177), 'NPQRST'),
   nuts((18, 121), [['6', 'M2.5 washers', 'under the heads of N'], ['2', 'M3 heat-set inserts 5.7 long', 'in the tongue of the head frame, for T']]),
   screw_totals((18, 93)),
   words((222, 121), SIDES + ['N: thread M2.5, depth and place of the screen’s posts are assumed. ' + GS, 'N: two of the eight posts stay empty.', 'N: tighten last, a little at a time.', 'T: these two hold shell and head together.', '     To open the head, undo only these two.'])])]
