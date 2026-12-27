"""pinout.svg: the computer's 40-pin header with the used pins, and close-ups of the four small connections."""
from svgkit import Sheet
# The colours of the real wires, as in connections.csv
V5, GND, SENSE, SERVO, RING, PRV, CAM, V12, TX = "#D62F2F", "#23262E", "#8B46D6", "#EDBE00", "#2470D8", "#FFFFFF", "#F07C12", "#8A94A3", "#8A4B2A"
INK, SOFT = "#1F2430", "#4A5160"
on = lambda c: INK if c in (SERVO, PRV) else "#fff"                            # writing on a coloured pin
word = lambda c: {SERVO: "#7A5C00", PRV: INK}.get(c, c)                       # writing beside it
edge = lambda c: ("#4A5160", 2.5) if c == PRV else ("none", 0)
s = Sheet(1560, 1120, "Desk Buddy pins")
# ---------------------------------------------------------------- header
s.text(30, 56, "The computer's 40 pins", 30, bold=True, kind="head"); s.text(30, 86, "Seen from the pin side. Pin 1 has a square pad.", 20, fill=SOFT)
USED = {2: ("5 V in", V5), 4: ("5 V in", V5), 6: ("GND", GND), 9: ("GND", GND), 8: ("servo, through 1 kΩ", TX), 10: ("servo, direct", SERVO),
        11: ("sense, 1 kΩ", SENSE), 12: ("buzzer, 330 Ω", PRV), 19: ("ring data, 330 Ω", RING)}
P, Y0, XL, XR = 45, 134, 272, 322
s.rect(XL - 30, Y0 - 28, XR - XL + 60, 10 * P + 6, "#FFF", "#6B7484", 3, 12)
s.rect(XL - 26, Y0 + 10 * P - 16, XR - XL + 52, 10 * P - 6, "#F4F6F9", "none", 0, 12)
for n in range(1, 41):
    x, y = (XL if n % 2 else XR), Y0 + (n - 1) // 2 * P
    t, c = USED.get(n, ("", "#DDE2EA"))
    s.rect(x - 18, y - 18, 36, 36, c, *edge(c), 5 if n == 1 else 18)
    if n == 7:
        s.raw(f'<path d="M{x-13} {y-13}l26 26m0-26l-26 26" stroke="#B32020" stroke-width="5" stroke-linecap="round"/>')
        s.text(x - 34, y + 7, "cut off, hole blocked", 20, "end", "#B32020", True); continue
    s.text(x, y + 7, str(n), 19.5, "middle", on(c) if t else "#6A7282", bool(t))
    if t: s.text(x - 34 if n % 2 else x + 34, y + 7, t, 20, "end" if n % 2 else "start", word(c), True)
s.text(XR + 40, Y0 + 7 * P + 7, "One 2 × 10 plug", 20, bold=True); s.text(XR + 40, Y0 + 7 * P + 33, "holds pins 1 to 20", 20, fill=SOFT)
s.text(XR + 40, Y0 + 14 * P + 7, "Pins 21 to 40", 20, bold=True); s.text(XR + 40, Y0 + 14 * P + 33, "stay empty", 20, fill=SOFT)
s.text(30, 1068, "The blocked hole 7 is meant to stop the plug going on", 20); s.text(30, 1094, "turned round, which would put 5 V on the 3.3 V pin.", 20)
# ---------------------------------------------------------------- panels
def panel(x, y, w, h, t, sub=""):
    s.rect(x, y, w, h, "#F4F6F9", "none", 0, 22); s.areas.append((x, y, x + w, y + h)); s.text(x + 20, y + 38, t, 24, bold=True, kind="head")
    if sub: s.text(x + 20, y + 65, sub, 20, fill=SOFT)
def res(x, y, t, w=86, up=False):
    ww, hh = (w, 34); s.rect(x - ww / 2, y - hh / 2, ww, hh, "#fff", INK, 2.5, 6); s.boxes.append((x - ww / 2, y - hh / 2, x + ww / 2, y + hh / 2, t)); s.text(x, y + 7, t, 20, "middle", INK, True)
def term(x, y, t, col, w=None, sub=None):
    from svgkit import width
    w = w or width(t, 20, "text", True) + 22; s.rect(x, y - 19, w, 38, col, *edge(col), 9); s.boxes.append((x, y - 19, x + w, y + 19, t)); s.text(x + w / 2, y + 7, t, 20, "middle", on(col), True)
    return x + w
def diode(x, y, col, vertical=False):
    d = f"M{x-13} {y-13}v26l24-13z" if not vertical else f"M{x-13} {y-13}h26l-13 24z"
    bar = f"M{x+12} {y-15}v30" if not vertical else f"M{x-15} {y+12}h30"
    s.raw(f'<path d="{d}" fill="{col}"/><path d="{bar}" stroke="{col}" stroke-width="5"/>')
def ground(x, y): s.raw(f'<path d="M{x-18} {y}h36M{x-11} {y+8}h22M{x-4} {y+16}h8" stroke="{GND}" stroke-width="4" stroke-linecap="round"/>')
AX, BX, W1 = 600, 1080, 460
# A: switch
panel(AX, 20, W1, 480, "Privacy switch, from behind", "Six pins, two sides. The middle ones are fed.")
cx = AX + W1 / 2; s.rect(cx - 72, 122, 144, 260, "#FDECEC", "#D88", 2.5, 14)
s.text(cx - 34, 150, "1", 21, "middle", SOFT, True); s.text(cx + 34, 150, "2", 21, "middle", SOFT, True)
rows = ((190, "LIVE"), (268, "middle"), (346, "PRIVATE"))
lab = {(0, 0): (("12 V to the", "mic board"), V12), (0, 1): (("12 V from", "cut-out K1"), V12), (0, 2): (("nothing",), "#B9C0CC"),
       (1, 0): (("5 V to the", "camera, N7"), CAM), (1, 1): (("5 V from", "fuse F1"), V5), (1, 2): (("red light,", "sense"), PRV)}
for r, (y, _) in enumerate(rows):
    for c in (0, 1):
        t, col = lab[c, r]; x = cx + (34 if c else -34); s.rect(x - 14, y - 20, 28, 40, col, "#4A5160" if col == PRV else "#fff", 2, 6)
        ex = cx + (92 if c else -92)
        if t[0] != "nothing": s.wire([(x + (14 if c else -14), y), (ex, y)], col, 5, casing=False)
        for i, l in enumerate(t): s.text(ex + (8 if c else -8), y + 7 + (i - (len(t) - 1) / 2) * 25, l, 20, "start" if c else "end", INK)
s.text(AX + 20, 418, "Top pair joined to the middle: LIVE.", 20); s.text(AX + 20, 444, "Bottom pair joined: PRIVATE. The lever often", 20); s.text(AX + 20, 470, "points the other way: check with the meter.", 20)
# B: level shifter
panel(BX, 20, W1, 480, "Level shifter SN74AHCT125N", "Seen from above, notch at the top.")
cx = BX + W1 / 2; s.rect(cx - 62, 104, 124, 306, "#2B303B", "none", 0, 10); s.raw(f'<path d="M{cx-16} 104a16 16 0 0 0 32 0z" fill="#F4F6F9"/>')
PIN = {1: ("GND", GND), 2: ("from N8", RING), 3: ("to 330 Ω", RING), 4: ("5 V", V5), 5: ("5 V", V5), 6: ("leave free", ""), 7: ("GND", GND),
       8: ("leave free", ""), 9: ("5 V", V5), 10: ("5 V", V5), 11: ("leave free", ""), 12: ("5 V", V5), 13: ("5 V", V5), 14: ("5 V", V5)}
for n, (t, col) in PIN.items():
    left = n < 8; y = 136 + (n - 1 if left else 14 - n) * 41; x = cx + (-62 if left else 62)
    s.rect(x - (22 if left else 0), y - 9, 22, 18, col or "#C5CBD6", "none", 0, 3)
    s.text(cx + (-40 if left else 40), y + 7, str(n), 20, "middle", "#fff", True); s.text(x + (-30 if left else 30), y + 7, t, 20, "end" if left else "start", col or "#6A7282", bool(col))
s.text(BX + 20, 444, "Pin 2 also has 10 kΩ to GND: ring stays calm", 20); s.text(BX + 20, 470, "with the computer off. 100 nF from 14 to 7.", 20)
# C: servo line
panel(AX, 520, W1, 480, "Servo connection", "On the head board. One wire carries both ways.")
x = AX + 20
a = term(x, 640, "pin 8", TX); b = term(x, 712, "pin 10", SERVO)
s.wire([(a, 640), (x + 150, 640)], TX, 5, casing=False); s.wire([(x + 170, 640), (x + 262, 640), (x + 262, 712)], SERVO, 5, casing=False); s.wire([(b, 712), (x + 330, 712)], SERVO, 5, casing=False); res(x + 160, 640, "1 kΩ"); s.dot(x + 262, 712, SERVO)
v = term(x, 784, "5 V rail", V5); g = term(x, 856, "GND rail", GND)
s.wire([(v, 784), (x + 330, 784)], V5, 5, casing=False); s.wire([(g, 856), (x + 330, 856)], GND, 5, casing=False)
s.rect(x + 324, 676, 92, 216, "#fff", "#6B7484", 2.5, 10)
for y, n, col in ((712, "3", SERVO), (784, "2", V5), (856, "1", GND)): s.rect(x + 334, y - 17, 34, 34, col, "none", 0, 6); s.text(x + 351, y + 7, n, 20, "middle", on(col), True)
s.text(x + 394, 791, "J3", 20, "middle", SOFT, True); s.text(x + 416, 664, "tilt servo plug", 20, "end", INK, True)
s.wire([(x + 262, 712), (x + 262, 736)], SERVO, 5, casing=False, dash="4 4")
s.text(x + 110, 757, "link to N10, open", 20, "start", SOFT)
s.text(x, 936, "ROBOTIS plug order: 1 GND, 2 power, 3 data.", 20); s.text(x, 962, "The one-resistor line is not from ROBOTIS.", 20); s.text(x, 988, "Fallback: their U2D2 USB adapter.", 20)
# D: red light and sense
panel(BX, 520, W1, 480, "Red light and sense wire", "On the base board.")
x = BX + 20
e = term(x, 640, "switch, side 2, PRIVATE", PRV); y1, y2 = 714, 850
s.wire([(x + 40, 659), (x + 40, y2), (x + 118, y2)], PRV, 5, casing=False); s.wire([(x + 40, y1), (x + 225, y1)], PRV, 5, casing=False); s.dot(x + 40, y1, INK)
res(x + 128, y1, "330 Ω"); diode(x + 232, y1, "#D62F2F"); s.wire([(x + 246, y1), (x + 366, y1), (x + 366, y1 + 24)], GND, 5, casing=False); ground(x + 366, y1 + 26)
s.text(x + 232, y1 - 26, "red LED", 20, "middle", "#B32020", True)
diode(x + 88, y2, INK); s.wire([(x + 101, y2), (x + 286, y2)], PRV, 5, casing=False); res(x + 186, y2, "10 kΩ")
s.wire([(x + 286, y2), (x + 286, y2 + 88)], SENSE, 5, casing=False); res(x + 286, y2 + 46, "22 kΩ"); ground(x + 286, y2 + 92)
s.wire([(x + 286, y2), (x + 338, y2)], SENSE, 5, casing=False); s.dot(x + 286, y2, SENSE); term(x + 338, y2, "N9", SENSE)
s.text(x + 88, y2 - 26, "1N4148", 20, "middle", INK, True); s.text(x + 318, y2 - 30, "3.1 V in PRIVATE", 20, "middle", "#6C2FB0", True)
s.text(x, 922, "The 1N4148 stops the", 20); s.text(x, 948, "computer from lighting", 20); s.text(x, 974, "the red LED by itself.", 20)
s.text(600, 1040, "Colours are the real wire colours. Long leg of the red LED: the 330 Ω side.", 20, bold=True)
s.text(600, 1068, "Bar in a diode sign: the stripe on the diode. Pin numbers follow the Raspberry Pi header: compare", 20, fill=SOFT)
s.text(600, 1094, "them with the print on the board, and do test T5 before the first power-up. Not built or tested yet.", 20, fill=SOFT)
s.save("pinout")
