"""Hole-by-hole layout of the three hand-soldered boards. Writes boards.csv. Run: python boards.py, then check_boards.py, then draw_boards.py.
Holes are written with a small letter and a number (f4), parts and wires with capitals (F1, B07). All boards are seen from the component side:
base board and guard board with the rear of the robot at the top, head board with its upper edge at the top."""
import csv, pathlib
HERE = pathlib.Path(__file__).parent
R = []
def part(b, i, note, *leads):
    for lead, hole, net in leads: R.append((b, "part", i, lead, hole, net, note))
def wire(b, net, **at):
    for i, hole in at.items(): R.append((b, "wire", i, "", hole, net, ""))
_n = {"base": 0, "head": 0, "guard": 0}
def join(b, net, holes, thick=False):
    _n[b] += 1
    R.append((b, "bridge", f"{dict(base='S', head='T', guard='U')[b]}{_n[b]}", "", holes, net, "THICK: bare tinned 22 AWG wire, soldered at every hole" if thick else "solder or a thin bare wire"))
def run(a, z):
    """All holes from a to z along one row or column."""
    (c0, r0), (c1, r1) = ((ord(h[0]), int(h[1:])) for h in (a, z)); n = max(abs(c1 - c0), abs(r1 - r0)); assert c0 == c1 or r0 == r1
    return " ".join(f"{chr(c0 + (c1 - c0) * k // n)}{r0 + (r1 - r0) * k // n}" for k in range(n + 1))
b = "base"  # ------------------------------------------------------------------ 14 x 11 holes
NC = "not connected"
part(b, "U1", "SN74AHCT125N, soldered straight in, no socket. Notch and pin 1 toward column f",
     *[(str(p), h, n) for p, h, n in ((1, "g4", "GND"), (2, "h4", "RING_3V3"), (3, "i4", "RING_OUT"), (4, "j4", "5V"), (5, "k4", "5V"), (6, "l4", NC), (7, "m4", "GND"),
       (8, "m1", NC), (9, "l1", "5V"), (10, "k1", "5V"), (11, "j1", NC), (12, "i1", "5V"), (13, "h1", "5V"), (14, "g1", "5V"))])
part(b, "F1", "MF-R050, 0.5 A, lying flat toward column a", ("in", "f9", "5V"), ("out", "f11", "5V_F1"))
part(b, "F2", "MF-R110, 1.1 A, lying flat toward column a", ("in", "f4", "5V"), ("out", "f2", "5V_F2"))
part(b, "C3", "100 nF, either way round", ("1", "k5", "5V"), ("2", "l5", "GND"))
part(b, "R2", "10 k", ("1", "h6", "RING_3V3"), ("2", "h9", "GND"))
part(b, "R4", "330 ohm", ("1", "i5", "RING_OUT"), ("2", "i8", "RING_5V"))
part(b, "D2", "1N4148, stripe at j6", ("stripe", "j6", "SENSE_A"), ("plain", "j9", "5V_PRIVATE"))
part(b, "R5", "10 k", ("1", "k6", "SENSE_A"), ("2", "k9", "SENSE"))
part(b, "R6", "22 k", ("1", "l6", "GND"), ("2", "l9", "SENSE"))
part(b, "R3", "330 ohm", ("1", "j11", "5V_PRIVATE"), ("2", "m11", "LED"))
wire(b, "5V", B08="e8", B15="f6"); wire(b, "5V_HEAD", B30="e6", N1="d6", N2="d7")
wire(b, "GND", B10="g5", B27="g6", N3="g7", N4="g8", B16="g9", B18="g10", B14="h10", B23="h11")
wire(b, "5V_F1", B11="g11"); wire(b, "5V_F2", B19="f1"); wire(b, "5V_PRIVATE", B12="j10"); wire(b, "LED", B13="n11")
wire(b, "RING_3V3", N8="h5"); wire(b, "RING_5V", B17="i9"); wire(b, "SENSE", N9="l10")
join(b, "5V", run("f4", "f9"), True); join(b, "5V", "e8 f8", True); join(b, "5V_HEAD", "d6 e6 e7 d7", True)       # e6 and f6, e7 and f7 stay apart
join(b, "GND", run("g4", "g10"), True)
join(b, "5V", "f4 f3 g3 g2"); join(b, "5V", run("g2", "l2"))
for c in "ghikl": join(b, "5V", f"{c}1 {c}2")
join(b, "5V", "k2 k3 k4 k5"); join(b, "5V", "j4 k4")
join(b, "GND", run("g7", "l7")); join(b, "GND", "l7 l6 l5 m5 m4"); join(b, "GND", "g9 h9 h10 h11")
join(b, "5V_F2", "f1 f2"); join(b, "5V_F1", "f11 g11"); join(b, "RING_3V3", "h4 h5 h6"); join(b, "RING_OUT", "i4 i5"); join(b, "RING_5V", "i8 i9")
join(b, "SENSE_A", "j6 k6"); join(b, "SENSE", "k9 l9 l10"); join(b, "5V_PRIVATE", "j9 j10 j11"); join(b, "LED", "m11 n11")
b = "head"  # ------------------------------------------------------------------ 14 x 10 holes
part(b, "J1", "JST XH 4-pin socket, the wall with the two slots toward the upper edge", *[(str(i + 1), h, n) for i, (h, n) in enumerate((("b2", "5V_HEAD"), ("c2", "5V_HEAD"), ("d2", "GND"), ("e2", "GND")))])
part(b, "J2", "JST XH 6-pin socket, the wall with the two slots toward the upper edge",
     *[(str(i + 1), h, n) for i, (h, n) in enumerate((("h2", "CAM5V"), ("i2", "SENSE"), ("j2", "RING_3V3"), ("k2", "ARM_DATA"), ("l2", "USB_MIC_DP"), ("m2", "USB_MIC_DM")))])
part(b, "J3", "JST EH 3-pin socket, the wall with the open corners toward the upper edge", ("1", "f9", "GND"), ("2", "e9", "5V_HEAD"), ("3", "d9", "SERVO_DATA"))
part(b, "C2", "470 uF 16 V, standing, stripe at e6", ("plus", "d6", "5V_HEAD"), ("stripe", "e6", "GND"))
part(b, "D1", "1N5817, stripe at h7", ("plain", "h4", "CAM5V"), ("stripe", "h7", "CAM5V_D"))
part(b, "R8", "1 k", ("1", "i4", "SENSE"), ("2", "i7", "SENSE_PIN"))
part(b, "R7", "330 ohm", ("1", "j4", "RING_3V3"), ("2", "j7", "RING_PIN"))
part(b, "R1", "1 k", ("1", "k8", "SERVO_DATA"), ("2", "n8", "SERVO_TX"))
part(b, "R9", "330 ohm", ("1", "k10", "BUZZ_PIN"), ("2", "n10", "BUZZ"))
part(b, "JP1", "two bare pads. Do NOT join them: that is for a future arm", ("a", "k4", "ARM_DATA"), ("b", "k5", "SERVO_DATA"))
wire(b, "5V_HEAD", H01="a4", H02="b4", H12="c4")
wire(b, "GND", H13="e4", H03="f4", H04="g4", H21="g5", H26="g6", H11="g7")
wire(b, "CAM5V_D", H25="h8"); wire(b, "SENSE_PIN", H07="i8"); wire(b, "RING_PIN", H08="j8"); wire(b, "SERVO_DATA", H06="k7"); wire(b, "SERVO_TX", H05="n7")
wire(b, "BUZZ_PIN", H09="j10"); wire(b, "BUZZ", H10="n9"); wire(b, "USB_MIC_DP", H19="l4"); wire(b, "USB_MIC_DM", H20="m4")
join(b, "5V_HEAD", "b2 c2 c3 c4", True); join(b, "5V_HEAD", run("a4", "d4"), True); join(b, "5V_HEAD", "d4 d5 d6 d7 d8 e8 e9", True)
join(b, "GND", "d2 e2 e3 e4", True); join(b, "GND", run("e4", "g4"), True); join(b, "GND", "g4 g5 g6 g7 g8 g9 f9", True)
join(b, "GND", "e4 e5 e6")
for c, n in zip("hijklm", ("CAM5V", "SENSE", "RING_3V3", "ARM_DATA", "USB_MIC_DP", "USB_MIC_DM")): join(b, n, run(f"{c}2", f"{c}4"))
join(b, "CAM5V_D", "h7 h8"); join(b, "SENSE_PIN", "i7 i8"); join(b, "RING_PIN", "j7 j8")
join(b, "SERVO_DATA", run("k5", "k9")); join(b, "SERVO_DATA", "k9 j9 i9 i10"); join(b, "SERVO_DATA", run("i10", "d10")); join(b, "SERVO_DATA", "d10 d9")
join(b, "SERVO_TX", "n7 n8"); join(b, "BUZZ_PIN", "j10 k10"); join(b, "BUZZ", "n9 n10")
b = "guard"  # ----------------------------------------------------------------- 5 x 6 holes. If the regulator ever lets 12 V through, Q1 shorts the 5 V rail
part(b, "Q1", "BT151-500R thyristor, lying on its metal back beyond column e, on the heat cut-out. Legs straight, tips bent down", ("K", "e3", "GND"), ("A", "e4", "5V"), ("G", "e5", "GATE"))
part(b, "D3", "BZX79-B5V6, 5.6 V zener diode, stripe at a6", ("stripe", "a6", "5V"), ("plain", "d6", "GATE"))
part(b, "R10", "220 ohm", ("1", "b2", "GND"), ("2", "b5", "GATE"))
part(b, "C4", "100 nF, either way round, legs spread by one hole", ("1", "d3", "GND"), ("2", "d5", "GATE"))
wire(b, "5V", B07="a4", B08="a5", B26="c4"); wire(b, "GND", B09="a3", B10="a2", B27="c3")
join(b, "GND", run("a3", "e3"), True); join(b, "GND", "a2 a3", True); join(b, "GND", "b2 b3")
join(b, "5V", run("a4", "e4"), True); join(b, "5V", "a4 a5", True); join(b, "5V", "a5 a6")
join(b, "GATE", run("b5", "e5")); join(b, "GATE", "d5 d6")
with open(HERE / "boards.csv", "w", newline="", encoding="utf-8-sig") as f:
    w = csv.writer(f); w.writerow(["board", "kind", "id", "lead", "holes", "net", "note"]); w.writerows(R)
print(len(R), "lines in boards.csv")
