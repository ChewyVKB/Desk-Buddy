"""boards.svg: the three hand-soldered boards, hole by hole, drawn from boards.csv. Left: component side. Right: solder side, turned over like a page."""
import csv, pathlib
from svgkit import Sheet, width
HERE = pathlib.Path(__file__).parent
ROWS = list(csv.DictReader(open(HERE / "boards.csv", encoding="utf-8-sig"))); CONN = {r["id"]: r for r in csv.DictReader(open(HERE / "connections.csv", encoding="utf-8-sig"))}
INK, SOFT = "#1F2430", "#4A5160"
WIRE = {"red": "#D62F2F", "black": "#23262E", "orange": "#F07C12", "white": "#FFFFFF", "green": "#1E9E57", "blue": "#2470D8", "purple": "#8B46D6", "yellow": "#EDBE00", "brown": "#8A4B2A"}
NET = {"5V": "#D62F2F", "GND": "#23262E", "5V_F1": "#E77F7F", "5V_F2": "#E77F7F", "CAM5V": "#F07C12", "CAM5V_D": "#F2A862", "5V_PRIVATE": "#8A94A3", "LED": "#8A94A3", "BUZZ": "#8A94A3",
       "BUZZ_PIN": "#8A94A3", "USB_MIC_DM": "#8A94A3", "USB_MIC_DP": "#1E9E57", "RING_3V3": "#2470D8", "RING_PIN": "#2470D8", "RING_OUT": "#7FACEA", "RING_5V": "#2470D8", "5V_HEAD": "#A81E1E", "GATE": "#8B46D6",
       "SENSE": "#8B46D6", "SENSE_A": "#BD94E6", "SENSE_PIN": "#8B46D6", "SERVO_DATA": "#EDBE00", "ARM_DATA": "#B89600", "SERVO_TX": "#8A4B2A", "not connected": "#B9C0CC"}
SIZE = {"base": (40, 30, 12.70, 11, 3.5, ((-17, .2), (17, .2))), "head": (35, 25, 11.63, 10, 1.0, ((-14.5, 0), (14.5, 0))), "guard": (13.6, 17, 5.52, 6, 1.0, ((0, 5.52),))}; COLS = {"base": "abcdefghijklmn", "head": "abcdefghijklmn", "guard": "abcde"}
s = Sheet(1560, 1530, "Desk Buddy hand-soldered boards")
class View:
    def __init__(v, b, x, y, k, back=False):
        v.b, v.k, v.back = b, k, back; w, h, v.y1, v.rows, c, v.screws = SIZE[b]; v.x0, v.y0, v.w, v.h = x, y, w * k, h * k
        s.rect(x, y, v.w, v.h, "#EEF5EF", "#5E8C6E", 2.5, round(c * k, 1))
        for c in COLS[b]: s.text(v.at(c + "1")[0], y - 8, c, 20, "middle", SOFT, True)
        for r in range(1, v.rows + 1): s.text(x - 9, v.at(f"a{r}")[1] + 7, str(r), 20, "end", SOFT, True)
        for sx, sy in v.screws:
            X, Y = v.mm(sx, sy); s.raw(f'<circle cx="{X:g}" cy="{Y:g}" r="{2.5*k:g}" fill="#fff" stroke="#7B8494" stroke-width="1.5" stroke-dasharray="5 4"/>')
        for c in COLS[b]:
            for r in range(1, v.rows + 1):
                X, Y = v.at(f"{c}{r}")
                if any(((X - v.mm(*q)[0]) ** 2 + (Y - v.mm(*q)[1]) ** 2) ** .5 < 3.3 * k for q in v.screws): continue     # drilled away or under the screw head
                s.raw(f'<circle cx="{X:g}" cy="{Y:g}" r="{.42*k:g}" fill="#fff" stroke="#A9BFAF" stroke-width="2"/>')
        for sx, sy in v.screws:
            X, Y = v.mm(sx, sy); s.raw(f'<circle cx="{X:g}" cy="{Y:g}" r="{1.35*k:g}" fill="#DDE2EA" stroke="#4A5160" stroke-width="2"/>')
    def mm(v, x, y): return v.x0 + v.w / 2 + (-x if v.back else x) * v.k, v.y0 + v.h / 2 - y * v.k
    def at(v, h): return v.mm((ord(h[0]) - 97 - (len(COLS[v.b]) - 1) / 2) * 2.54, v.y1 - (int(h[1:]) - 1) * 2.54)
    def bridges(v):
        for thick in (True, False):
            for r in ROWS:
                if r["board"] != v.b or r["kind"] != "bridge" or r["note"].startswith("THICK") != thick: continue
                pts = [v.at(h) for h in r["holes"].split()]; c = NET[r["net"]]; d = "M" + "L".join(f"{a:g} {b:g}" for a, b in pts)
                w = (13 if thick else 6) if v.back else (6 if thick else 3)
                dash = "" if v.back else ' stroke-dasharray="9 6"'
                s.raw(f'<path d="{d}" fill="none" stroke="{c}" stroke-width="{w}" stroke-linejoin="round" stroke-linecap="{"round" if v.back else "butt"}"{dash}/>')
    def joints(v):
        for r in ROWS:
            if r["board"] != v.b: continue
            for h in r["holes"].split():
                x, y = v.at(h); lead = r["kind"] != "bridge" and r["id"] != "JP1"
                s.raw(f'<circle cx="{x:g}" cy="{y:g}" r="{7.5 if lead else 5}" fill="{NET[r["net"]]}" stroke="#fff" stroke-width="1.5"/>')
    def wires(v):
        for r in ROWS:
            if r["board"] != v.b or r["kind"] != "wire": continue
            x, y = v.at(r["holes"]); c = WIRE[CONN[r["id"]]["colour"]]; light = c in ("#FFFFFF", "#EDBE00"); w = 40
            s.rect(x - w / 2, y - 13, w, 26, c, "#4A5160" if light else "#fff", 1.5, 8); s.boxes.append((x - w / 2, y - 13, x + w / 2, y + 13, r["id"]))
            s.text(x, y + 6.8, r["id"], 19, "middle", INK if light else "#fff", True)
    def body(v, cx, cy, w, h, lines, size=19, fill="#FFFFFF", r=6, dy=0):
        """A part, seen from above: size in mm, centre in mm."""
        X, Y = v.mm(cx, cy); W, H = w * v.k, h * v.k
        s.raw(f'<rect x="{X-W/2:g}" y="{Y-H/2:g}" width="{W:g}" height="{H:g}" rx="{r}" fill="{fill}" fill-opacity=".7" stroke="{INK}" stroke-width="2"/>')
        s.boxes.append((X - W / 2, Y - H / 2, X + W / 2, Y + H / 2, lines[0] if lines else "")); n = len(lines); step = size + 3
        for i, l in enumerate(lines):
            s.text(X, Y + dy + (i - (n - 1) / 2) * step + size * .35, l, size, "middle", INK, i == 0, halo=True)
            if s.texts[-1][2] - s.texts[-1][0] > W - 3: print("  TOO WIDE for its part:", l, round(s.texts[-1][2] - s.texts[-1][0] - W))
        return X, Y, W, H
    def leg(v, h, square=False):
        x, y = v.at(h); s.raw(f'<rect x="{x-6:g}" y="{y-6:g}" width="12" height="12" rx="{1 if square else 6}" fill="{INK}" stroke="#fff" stroke-width="1.5"/>')
    def lead(v, a, b):
        (x, y), (p, q) = v.at(a), v.at(b); s.raw(f'<path d="M{x:g} {y:g}L{p:g} {q:g}" stroke="#7B8494" stroke-width="4"/>')
    def lying(v, i, a, b, length, thick, lines, stripe=None):
        v.lead(a, b); f = lambda h: ((ord(h[0]) - 97 - (len(COLS[v.b]) - 1) / 2) * 2.54, v.y1 - (int(h[1:]) - 1) * 2.54); (x, y), (p, q) = f(a), f(b); flat = y == q
        dy = {None: 0, "top": 6, "bottom": -7}[stripe]
        X, Y, W, H = v.body((x + p) / 2, (y + q) / 2, length if flat else thick, thick if flat else length, lines, fill="#FFF6DD" if i[0] == "R" else "#FBE3DC", dy=dy)
        if stripe: s.raw(f'<rect x="{X-W/2:g}" y="{Y-H/2+6 if stripe == "top" else Y+H/2-15:g}" width="{W:g}" height="9" fill="{INK}"/>')
        v.leg(a); v.leg(b)
    def lead_holes(v, i): return [r["holes"] for r in ROWS if r["board"] == v.b and r["id"] == i]
xy = lambda h, y1: ((ord(h[0]) - 97) * 2.54 - 16.51, y1 - (int(h[1:]) - 1) * 2.54)
K, KB, LX, RX = 17, 14, 52, 812
# ---------------------------------------------------------------- base board
s.text(24, 34, "Base board: component side", 26, bold=True, kind="head"); s.text(LX + 40 * K, 34, "40 × 30 mm, back of the robot at the top", 20, "end", SOFT)
v = View("base", LX, 70, K); v.bridges()
for i, t, a, b, wide in (("F1", ("F1", "MF-R050, 0.5 A", "lying flat"), "f9", "f11", 7.9), ("F2", ("F2", "MF-R110, 1.1 A", "lying flat"), "f2", "f4", 8.9)):
    (x, y), (_, q) = xy(a, 12.7), xy(b, 12.7); X, Y, W, H = v.body(x - 7.5, (y + q) / 2, 14, wide, t, 20, "#FFE9C7", 26)
    for h in (a, b): p = v.at(h); s.raw(f'<path d="M{X+W/2:g} {p[1]:g}H{p[0]:g}" stroke="#7B8494" stroke-width="4"/>'); v.leg(h)
(x1, y1), (x8, y8) = xy("g4", 12.7), xy("m1", 12.7); X, Y, W, H = v.body((x1 + x8) / 2, (y1 + y8) / 2, 19.3, 6.6, ("U1", "SN74AHCT125N"), 20, "#E3E8F0", 5, dy=14)
s.raw(f'<path d="M{X-W/2:g} {Y-10:g}a10 10 0 0 1 0 20" fill="#fff" stroke="{INK}" stroke-width="2"/>'); s.boxes.append((X - W / 2 + 16, Y + H / 2 - 25, X - W / 2 + 60, Y + H / 2, "p"))
for h in v.lead_holes("U1"): v.leg(h, h == "g4")
s.text(v.at("g4")[0] - 1, v.at("g4")[1] - 13, "1", 19, "middle", INK, True, halo=True)
(x, y), (p, _) = xy("k5", 12.7), xy("l5", 12.7); v.body((x + p) / 2, y, 5, 2.4, ("C3",), 19, "#DDEBFF"); v.leg("k5"); v.leg("l5")
v.lying("R2", "h6", "h9", 6.3, 2.4, ("R2", "10", "kΩ")); v.lying("R4", "i5", "i8", 6.3, 2.4, ("R4", "330", "Ω")); v.lying("D2", "j6", "j9", 4.0, 2.0, ("D2",), "top")
v.lying("R5", "k6", "k9", 6.3, 2.4, ("R5", "10", "kΩ")); v.lying("R6", "l6", "l9", 6.3, 2.4, ("R6", "22", "kΩ")); v.lying("R3", "j11", "m11", 6.3, 2.4, ("R3 330 Ω",))
v.wires()
s.text(RX - 28, 34, "Base board: solder side", 26, bold=True, kind="head"); s.text(RX + 40 * KB, 34, "turned over like a page", 20, "end", SOFT)
v = View("base", RX, 70, KB, True); v.bridges(); v.joints()
# ---------------------------------------------------------------- head board
Y2 = 676
s.text(24, Y2 - 36, "Head board: component side", 26, bold=True, kind="head"); s.text(LX + 40 * K, Y2 - 36, "35 × 25 mm, face side on the left", 20, "end", SOFT)
v = View("head", LX, Y2, K); v.bridges(); Y1 = 11.63
def socket(i, a, b, w, up, down, lines):
    (x, y), (p, _) = xy(a, Y1), xy(b, Y1); X, Y, W, H = v.body((x + p) / 2, y + (up - down) / 2, w, up + down, lines, 20, "#F3EFE2", 4, dy=24 if i != "J3" else 0)
    for h in v.lead_holes(i): v.leg(h, h == v.lead_holes(i)[0])
    return X, Y, W, H
for i, a, b, w, t in (("J1", "b2", "e2", 12.4, "J1 neck power"), ("J2", "h2", "m2", 17.4, "J2 neck signals")):
    X, Y, W, H = socket(i, a, b, w, 2.35, 3.4, (t,))
    for q in (-1, 1): s.raw(f'<rect x="{X + q*(W/2 - 40) - 9:g}" y="{Y-H/2-2:g}" width="18" height="9" fill="#fff" stroke="{INK}" stroke-width="2"/>')
    s.text(v.at(a)[0] - 18, v.at(a)[1] + 7, "1", 19, "middle", INK, True)
X, Y, W, H = socket("J3", "d9", "f9", 10.0, 2.2, 1.6, ())
s.text(v.at("d9")[0] - 22, v.at("d9")[1] + 7, "J3", 20, "middle", INK, True, halo=True); s.text(v.at("f9")[0] + 19, v.at("f9")[1] + 7, "1", 19, "middle", INK, True, halo=True)
for q in (-1, 1): s.raw(f'<path d="M{X+q*(W/2-14):g} {Y-H/2:g}V{Y-H/2+10:g}H{X+q*W/2:g}" fill="none" stroke="{INK}" stroke-width="2"/>')
(x, y), (p, _) = xy("d6", Y1), xy("e6", Y1); X, Y = v.mm((x + p) / 2, y); R0 = 4 * K
s.raw(f'<circle cx="{X:g}" cy="{Y:g}" r="{R0}" fill="#DDEBFF" fill-opacity=".7" stroke="{INK}" stroke-width="2"/><path d="M{X+R0*.62:g} {Y-R0*.78:g}A{R0} {R0} 0 0 1 {X+R0*.62:g} {Y+R0*.78:g}Z" fill="{INK}"/>')
s.boxes.append((X - R0, Y - R0, X + R0, Y + R0, "C2")); s.text(X - 4, Y - 36, "C2", 20, "middle", INK, True, halo=True); s.text(X - 4, Y + 32, "470 µF", 19, "middle", INK, halo=True)
s.text(v.at("d6")[0], Y - 13, "+", 24, "middle", INK, True, halo=True); s.text(v.at("e6")[0], Y - 13, "−", 24, "middle", INK, True, halo=True); v.leg("d6"); v.leg("e6")
v.lying("D1", "h4", "h7", 5.2, 2.7, ("D1", "1N", "5817"), "bottom"); v.lying("R8", "i4", "i7", 6.3, 2.4, ("R8", "1", "kΩ")); v.lying("R7", "j4", "j7", 6.3, 2.4, ("R7", "330", "Ω"))
v.lying("R1", "k8", "n8", 6.3, 2.4, ("R1 1 kΩ",)); v.lying("R9", "k10", "n10", 6.3, 2.4, ("R9 330 Ω",))
v.wires(); HC = v
s.text(RX - 28, Y2 - 36, "Head board: solder side", 26, bold=True, kind="head"); s.text(RX + 40 * KB, Y2 - 36, "turned over like a page", 20, "end", SOFT)
v = View("head", RX, Y2, KB, True); v.bridges(); v.joints()
def gap(v, dx, t):
    (x, a), (_, b) = v.at("k4"), v.at("k5"); y = (a + b) / 2
    s.raw(f'<path d="M{x-7:g} {y-7:g}l14 14m0-14l-14 14" stroke="#B32020" stroke-width="4" stroke-linecap="round"/>')
    if t: s.text(x + dx, y + 7 + (15 if dx > 0 else 0), t, 19, "middle", "#B32020", True, halo=True)
gap(HC, 41, "JP1"); gap(v, 0, "")
# ---------------------------------------------------------------- guard board
Y3 = 1190
s.text(24, Y3 - 40, "Guard board: component side", 26, bold=True, kind="head"); s.text(LX + 40 * K, Y3 - 40, "13.6 × 17 mm, robot’s back at the top", 20, "end", SOFT)
v = View("guard", LX, Y3, K); v.bridges()
for q in "345":
    a = v.at("e" + q); s.raw(f'<path d="M{a[0]:g} {a[1]:g}H{LX + 16.5 * K:g}" stroke="#7B8494" stroke-width="7"/>')
X, Y, W, H = v.body(17.6, 5.52 - 3 * 2.54, 15.4, 10.2, ("Q1", "BT151-500R", "metal side down,", "on the heat cut-out"), 20, "#E3E8F0", 4)
for q in "345": v.leg("e" + q, q == "3")
v.lying("D3", "a6", "d6", 4.25, 1.9, ("D3",)); (x, y) = v.at("a6"); (p, _) = v.at("d6"); s.raw(f'<rect x="{(x+p)/2 - 4.25*K/2 + 3:g}" y="{y - .95*K:g}" width="9" height="{1.9*K:g}" fill="{INK}"/>')
v.lying("R10", "b2", "b5", 6.3, 2.4, ("R10", "220", "Ω")); (x, y) = v.at("d4"); v.body((ord("d") - 97 - 2) * 2.54, 5.52 - 3 * 2.54, 2.4, 4.4, ("C4",), 19, "#DDEBFF"); v.leg("d3"); v.leg("d5")
v.wires()
s.text(RX - 28, Y3 - 40, "Guard board: solder side", 26, bold=True, kind="head"); s.text(RX + 40 * KB, Y3 - 40, "turned over like a page", 20, "end", SOFT)
v = View("guard", RX, Y3, K, True); v.bridges(); v.joints()
# ---------------------------------------------------------------- key and notes
kx = RX + 40 * KB + 24
def key(y, draw, *t):
    s.raw(draw)
    for i, l in enumerate(t): s.text(kx, y + 32 + i * 23, l, 19)
line = lambda y, w, c, d="": f'<path d="M{kx+4} {y}h70" stroke="{c}" stroke-width="{w}" stroke-linecap="{"butt" if d else "round"}"{d}/>'
dot = lambda y, r, c: f'<circle cx="{kx+9}" cy="{y}" r="{r}" fill="{c}" stroke="#fff" stroke-width="1.5"/>'
key(80, line(80, 13, "#D62F2F"), "bare tinned", "22 AWG wire"); key(164, line(164, 6, "#D62F2F"), "solder, or thin", "bare wire")
key(248, dot(248, 7.5, INK), "a lead or a wire", "comes through"); key(332, dot(332, 5, INK), "pad with solder", "only"); key(416, dot(416, 7.5, NET["not connected"]), "chip pin, joined", "to nothing")
def lines(y, *t):
    for i, l in enumerate(t):
        s.text(RX - 28, y + 27 * i, l, 20)
        if s.texts[-1][2] > 1548: print("  TOO WIDE:", l)
lines(524, "U1: no socket, pin 1 at g4. D2: 1N4148, stripe at j6. C3: 100 nF, either way round.",
      "Coloured labels: wires, ids as in connections.csv, put in from the component side.", "Dashed lines: bridges on the other side. Pale red: 5 V after a fuse.")
lines(Y2 + 25 * KB + 30, "J1 and J2: slots up, pin 1 on the left. J3 (servos): pin 1 on the right.", "C2: 470 µF, 16 V, stripe at e6. D1: 1N5817, stripe at h7.", "Red cross: k4 and k5 must not touch (JP1, for a future arm).")
for i, l in enumerate(("Q1: legs straight, only the tips bent down.", "Pins K, A, G go into e3, e4, e5. Its metal", "side is joined to 5 V: nothing bare may", "touch it. D3: BZX79-B5V6, stripe at a6.", "C4: 100 nF, either way round. Screw: M2.5 × 6", "at c1. If 5 V climbs above about 6.3 V, Q1", "shorts it, so the supply should shut off.")): s.text(RX + 13.6 * K + 40, Y3 + 30 + 30 * i, l, 20)
s.save("boards")
