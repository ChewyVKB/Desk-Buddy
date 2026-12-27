"""wiring.svg: the whole robot on one page. Base on the left, neck in the middle, head on the right."""
from svgkit import Sheet
# The colours of the real wires, as in connections.csv
C = dict(v12="#8A94A3", v5="#D62F2F", gnd="#23262E", cam="#F07C12", white="#FFFFFF", green="#1E9E57", ring="#2470D8", sense="#8B46D6", servo="#EDBE00",
         tx="#8A4B2A", own="#2AA7B8")
USB = [C["green"], C["white"]]
GLOW = "#FFE3C2"
s = Sheet(1560, 1120, "Desk Buddy wiring")
def panel(x, w, t, fill): s.rect(x, 16, w, 988, fill, "none", 0, 26); s.text(x + 20, 50, t, 28, bold=True, kind="head")
panel(16, 724, "Base", "#F4F6F9"); panel(754, 140, "Neck", "#E9ECF1"); panel(908, 636, "Head", "#F4F6F9")
s.text(774, 78, "10 wires", 20, fill="#4A5160"); s.text(774, 102, "one loop", 20, fill="#4A5160")
# big carrier boards
s.rect(230, 470, 495, 236, "#FFFFFF", "#6B7484", 2.5, 18); s.rect(935, 472, 250, 438, "#FFFFFF", "#6B7484", 2.5, 18)
# ---------------- wires that the switch cuts (glow underneath)
s.wire([(545, 248), (650, 248), (650, 218)], C["v12"], 6, glow=GLOW)
s.wire([(545, 350), (950, 350)], C["cam"], 6, glow=GLOW)
# 12 V
s.wire([(206, 100), (300, 100)], C["own"], 6)
s.wire([(400, 140), (400, 232)], C["v12"], 6)
s.wire([(314, 140), (314, 152), (112, 152), (112, 240)], C["gnd"]); s.wire([(330, 172), (140, 172), (140, 240)], C["v12"])
# sound
s.wire([(575, 98), (575, 126)], C["own"]); s.wire([(680, 98), (680, 126)], C["own"])
# USB of the microphones
s.bundle([(725, 172), (935, 172)], USB)
# 5 V
s.pair([(126, 330), (126, 586), (245, 586)], C["v5"], C["gnd"], 6)
s.wire([(596, 586), (612, 586)], C["v5"]); s.pair([(1275, 586), (708, 586)][::-1], C["v5"], C["gnd"], 7, 9)
s.wire([(400, 505), (400, 366)], C["v5"])
s.wire([(300, 366), (300, 425), (522, 425), (522, 530), (560, 530)], C["white"])
s.wire([(650, 505), (650, 456)], C["white"])
s.wire([(725, 530), (950, 530)], C["sense"]); s.wire([(1170, 530), (1275, 530)], C["sense"])
# ring
s.wire([(950, 650), (725, 650)], C["ring"]); s.wire([(1170, 650), (1275, 650)], C["ring"])
s.wire([(520, 690), (520, 772)], C["v5"]); s.wire([(604, 690), (604, 772)], C["gnd"]); s.wire([(650, 690), (650, 772)], C["ring"])
# arm
s.pair([(322, 690), (322, 798)], C["v5"], C["gnd"]); s.wire([(430, 870), (950, 870)], C["servo"], dash="12 7")
# servo
s.bundle([(1170, 706), (1275, 706)], [C["tx"], C["servo"]])
s.pair([(1185, 752), (1518, 752), (1518, 188)], C["v5"], C["gnd"])
def servo(x0, x1, y): s.wire([(x0, y - 10), (x1, y - 10)], C["gnd"]); s.wire([(x0, y), (x1, y)], C["v5"], casing=False); s.wire([(x0, y + 10), (x1, y + 10)], C["servo"], casing=False)
servo(1170, 1255, 808); servo(1385, 1405, 808)
s.wire([(978, 725), (978, 786)], C["servo"]); s.wire([(978, 830), (978, 848)], C["servo"], dash="5 5")
# head USB, picture
s.bundle([(1015, 226), (1015, 306)], USB); s.bundle([(1100, 140), (1290, 140)], USB)
s.bundle([(1297, 460), (1297, 208), (1100, 208)], [C["v5"], C["white"], C["green"], C["gnd"]], 4, 8)
s.wire([(1465, 460), (1465, 192)], C["own"], 8); s.wire([(1385, 460), (1385, 425)], C["white"])
# short links from the rails to the blocks beside them
s.wire([(430, 556), (430, 576)], C["v5"]); s.wire([(330, 598), (330, 626)], C["v5"]); s.pair([(570, 598), (570, 626)], C["v5"], C["gnd"]); s.wire([(580, 556), (580, 576)], C["gnd"])
# ---------------- base boxes
s.box(36, 62, 170, 78, "Wall supply", ["27 W, USB-C"]); s.box(300, 62, 190, 78, "HUSB238", ["set to 12 V, 2 A"])
s.box(512, 58, 110, 42, "Speaker", tsize=21); s.box(632, 58, 93, 42, "4 mics", tsize=21)
s.box(515, 126, 210, 92, "Microphone board", ["hears, plays sound", "dead in PRIVATE"], fill="#FFF4E6", stroke="#F07C12", tsize=22)
s.box(36, 240, 180, 90, "Pololu", ["makes 5 V, 5 A"])
NEW = dict(fill="#E9F7EE", stroke="#1E9E57")
s.box(330, 147, 170, 38, "F3 3 A, K1 75 °C", tsize=19, **NEW); s.box(36, 408, 180, 92, "Guard board", ["shorts 5 V if", "it climbs too high"], tsize=22, **NEW)
s.box(463, 714, 114, 34, "F5, 0.5 A", tsize=19, r=8, **NEW)
s.rect(236, 218, 328, 162, "#FDECEC", "#D88", 2.5, 16); s.boxes.append((236, 218, 564, 380, "switch"))
s.text(240, 209, "Privacy switch", 23, bold=True, kind="head")
for y in (232, 332):
    for x, t in ((300, "PRIVATE"), (400, "middle"), (500, "LIVE")):
        s.rect(x - 46, y, 92, 34, "#fff", "#D88", 1.5, 9); s.text(x, y + 24, t, 20, "middle", bold=t == "LIVE")
s.text(400, 292, "side 1 cuts the microphones", 20, "middle"); s.text(400, 317, "side 2 cuts the camera", 20, "middle")
s.box(575, 405, 150, 52, "Red light", tsize=22)
s.text(242, 494, "Base board", 21, bold=True, kind="head")
s.box(355, 505, 150, 56, "Fuse F1", ["0.5 A"], tsize=21); s.box(560, 505, 152, 56, "330 Ω, diode", ["10 k and 22 k"], tsize=20)
s.box(245, 571, 353, 31, "5 V and GND rails", tsize=20, fill="#F1F3F7", r=8); s.box(610, 569, 102, 35, "F4, 4 A", tsize=19, r=8, **NEW)
s.box(245, 622, 170, 68, "Fuse F2", ["1.1 A"], tsize=21); s.box(470, 622, 242, 68, "Level shifter", ["10 k, 330 Ω, 100 nF"], tsize=21)
s.box(470, 772, 242, 62, "Light ring", ["70 lights, 470 µF"]); s.box(245, 798, 185, 88, "Arm plug", ["spare, covered"], dash="7 5")
# ---------------- head boxes
s.box(935, 112, 165, 114, "USB hub", ["CH334F", "port 4 is spare"])
s.box(950, 306, 215, 90, "Camera", ["through a 1N5817", "dead in PRIVATE"], fill="#FFF4E6", stroke="#F07C12")
s.box(1290, 62, 242, 130, "Screen", ["5.5 inch, 1440 × 2560", "sockets: Touch,", "HDMI, Power"])
s.box(1320, 366, 132, 59, "Buzzer", ["pin 12, 330 Ω"], tsize=21)
s.rect(1275, 460, 222, 272, "#fff", "#9AA3B2", 2); s.boxes.append((1275, 460, 1497, 732, "cm5"))
s.text(1386, 490, "CM5-NANO-B", 23, "middle", bold=True, kind="head")
for y, a, b in ((537, "11", "sense"), (580, "2, 4", "5 V"), (605, "6, 9", "GND"), (657, "19", "ring light"), (713, "8, 10", "servos")):
    s.text(1290, y, a, 20, bold=True); s.text(1352, y, b, 20, fill="#4A5160")
s.text(950, 498, "Head board", 21, bold=True, kind="head")
s.box(950, 508, 220, 44, "1 kΩ", tsize=20); s.box(950, 571, 220, 31, "5 V and GND rails", tsize=20, fill="#F1F3F7", r=8)
s.box(950, 628, 220, 44, "330 Ω", tsize=20); s.box(950, 688, 220, 37, "servo line, 1 kΩ", tsize=20)
s.box(1040, 735, 130, 34, "5 V to screen", tsize=19, r=8); s.box(950, 786, 220, 44, "servo socket", tsize=20); s.box(950, 848, 220, 44, "arm link, open", tsize=20, dash="7 5")
s.box(1255, 772, 130, 74, "Tilt servo", ["ID 2"], tsize=22); s.box(1405, 772, 130, 74, "Pan servo", ["ID 1"], tsize=22)
# ---------------- labels
s.text(253, 88, "12 V", 20, "middle", "#4A5160", True); s.text(178, 206, "12 V", 20, "middle", "#4A5160", True); s.text(412, 213, "12 V", 20, fill="#4A5160", bold=True)
s.text(662, 278, "12 V only", 20, "middle", "#B25600", True, halo=False); s.text(662, 302, "in LIVE", 20, "middle", "#B25600", True)
s.text(144, 376, "5 V", 20, fill="#B32020", bold=True)
def lane(y, a, b, col, up=13): s.text(824, y - up, a, 20, "middle", col, True); s.text(824, y + 28 + (up - 13), b, 20, "middle", "#4A5160")
lane(172, "USB pair", "N5, N6", "#12753E"); lane(350, "camera 5 V", "N7", "#B25600", 18); lane(870, "arm data", "N10", "#7A5C00")
s.text(824, 517, "N9 sense", 20, "middle", "#6C2FB0", True); s.text(824, 637, "N8 ring data", 20, "middle", "#1A56AD", True)
s.text(824, 570, "N1, N2: 5 V", 20, "middle", "#B32020", True); s.text(824, 613, "N3, N4: GND", 20, "middle", "#23262E", True)
s.text(1195, 126, "touch", 20, "middle", "#12753E", True); s.text(1195, 165, "no red wire", 20, "middle", "#4A5160")
s.text(1195, 189, "USB with 5 V", 20, "middle", "#12753E", True); s.text(1027, 262, "USB", 20, fill="#12753E", bold=True); s.text(1027, 287, "no red wire", 20, fill="#4A5160")
s.text(1453, 300, "HDMI", 20, "end", "#177480", True)
# ---------------- notes
s.note(245, 912, 480, 78, ["Orange glow: dead in PRIVATE. Those two USB", "cables have no red wire: nothing else feeds them."])
for i, l in enumerate(("Blocks on a board take 5 V and GND from its rails. The servos'", "own cables may have other colours: go by the pin order. Every", "wire is in connections.csv. Fuses sit in the + wire only.")): s.text(935, 938 + 26 * i, l, 20, fill="#4A5160")
x = 24
for k, t in (("v12", "12 V"), ("v5", "5 V"), ("gnd", "GND"), ("cam", "camera 5 V"), ("white", "USB −, red light, buzzer"), ("green", "USB +"), ("ring", "ring light"), ("sense", "sense"), ("servo", "servos, arm"), ("tx", "pin 8"), ("own", "maker's cable")):
    from svgkit import width
    s.wire([(x, 1034), (x + 26, 1034)], C[k], 7, casing=False); s.text(x + 34, 1041, t, 20); x += 34 + width(t, 20) + 21
s.text(24, 1076, "Unplug before touching a wire. Measure each voltage before connecting the board that needs it. Never plug a servo in or out while it has power.", 20, bold=True)
s.text(24, 1104, "Line colours are the real wire colours. N wires cross the neck: 5 V and GND are 22 AWG, camera 5 V is 26 AWG, signals are 30 AWG. Not built or tested yet.", 20, fill="#4A5160")
s.save("wiring")
