"""Checks boards.csv on its own: builds the nets from the holes that the bridges join, then compares with connections.csv and electronics.md,
and checks sizes, outline, mounting holes and heights. The sizes and the intended circuit are written here again, not taken from boards.py."""
import collections, csv, itertools, math, pathlib, re, sys
sys.stdout.reconfigure(encoding="utf-8"); HERE = pathlib.Path(__file__).parent
ROWS = list(csv.DictReader(open(HERE / "boards.csv", encoding="utf-8-sig"))); CONN = list(csv.DictReader(open(HERE / "connections.csv", encoding="utf-8-sig")))
P = 2.54; COLS = {"base": 14, "head": 14, "guard": 5}; X = lambda b, c: (ord(c) - ord("a") - (COLS[b] - 1) / 2) * P
# outline w x h, y of row 1, rows, screws, highest part allowed at (x, y); all from the 3D model's base_board, head_board and guard_board files, middle of the board = 0, 0
BOARD = {"base": dict(w=40, h=30, corner=3.5, y1=12.70, rows=11, screws=((-17, .2), (17, .2)), tall=lambda y: 8.2 if y < -5.5 else 9.0),
         "head": dict(w=35, h=25, corner=1.0, y1=11.63, rows=10, screws=((-14.5, 0), (14.5, 0)), tall=lambda y: 12.0),
         "guard": dict(w=13.6, h=17, corner=1.0, y1=5.52, rows=6, screws=((0, 5.52),), tall=lambda y: 6.8)}
HEAD_R, PAD_R = 2.5, .9                                                       # M2.5 pan head 5.0 across; solder pad (assumed)
WIRE_D = {"22": 1.7, "26": 1.5, "30": .8}
xy = lambda b, h: (X(b, h[0]), BOARD[b]["y1"] - (int(h[1:]) - 1) * P)
bad = []
def need(ok, text): 
    if not ok: bad.append(text)
# ------------------------------------------------------------------ 1. nets from the bridges
up = {}
def find(a):
    up.setdefault(a, a)
    while up[a] != a: a = up[a]
    return a
used, thick = collections.defaultdict(list), []
for r in ROWS:
    b, hs = r["board"], r["holes"].split()
    for h in hs:
        need("a" <= h[0] < chr(97 + COLS[b]) and 1 <= int(h[1:]) <= BOARD[b]["rows"], f"{b}: hole {h} does not exist"); find((b, h))
    if r["kind"] == "bridge":
        for a, z in zip(hs, hs[1:]):
            need(abs(ord(a[0]) - ord(z[0])) + abs(int(a[1:]) - int(z[1:])) == 1, f"{b} {r['id']}: {a} and {z} are not neighbours"); up[find((b, a))] = find((b, z))
    elif r["id"] != "JP1": used[(b, hs[0])].append(r["id"] + ("." + r["lead"] if r["lead"] else ""))
for k, v in used.items(): need(len(v) == 1, f"two leads in one hole: {k} {v}")
name = {}
for r in ROWS:
    for h in r["holes"].split():
        k = find((r["board"], h)); old = name.setdefault(k, r["net"]); need(old == r["net"], f"SHORT on the {r['board']} board at {h}: {old} and {r['net']}")
by = collections.defaultdict(set)
for k, n in name.items(): by[(k[0], n)].add(k)
for (b, n), roots in by.items(): need(len(roots) == 1 or n == "not connected", f"{b}: net {n} is in {len(roots)} separate pieces")
net = lambda b, h: name[find((b, h))]
# ------------------------------------------------------------------ 2. against connections.csv
have = {(r["board"], r["id"]): net(r["board"], r["holes"]) for r in ROWS if r["kind"] == "wire"}
leads = {(r["board"], r["id"], r["lead"]): net(r["board"], r["holes"]) for r in ROWS if r["kind"] == "part"}
want, nwire = set(), 0
for r in CONN:
    for side in ("from", "to"):
        b = {"Base board": "base", "Head board": "head", "Guard board": "guard"}.get(r[side + "_part"])
        if not b: continue
        plug = re.search(r"\b(J[123]) pin (\d)$", r[side + "_pin"])
        if plug and (r["id"][0] == "N" or plug[1] == "J3"):                      # the wire ends in a plug, not in the board
            got = leads.get((b, plug[1], plug[2])); need(got == r["signal"], f"{r['id']}: {plug[0]} is {got}, should be {r['signal']}"); nwire += 1
        else:
            got = have.get((b, r["id"])); want.add((b, r["id"])); need(got == r["signal"], f"{r['id']} on the {b} board is on {got}, should be {r['signal']}"); nwire += 1
need(set(have) == want, f"wires that differ from connections.csv: {set(have) ^ want}")
# ------------------------------------------------------------------ 3. against the parts table in electronics.md and the intended circuit
table = {}
for ids, where, vals in re.findall(r"^\| ([A-Z]\w+(?:, \w+)*) \((base|head|guard|at the ring)\) \| ([^|]+) \|", (HERE / "electronics.md").read_text(encoding="utf-8"), re.M):
    ids, vals = ids.split(", "), re.split(r", (?=[\dXEB])", vals.replace("resettable fuses ", "").replace("**", ""))
    for i, v in itertools.zip_longest(ids, vals[:len(ids)], fillvalue=vals[0]): table[i] = (where, v.replace(", lying flat", "").strip())
listed = {i for i, (w, _) in table.items() if w != "at the ring"} | {"U1"}; placed = {k[1] for k in leads}
need(listed == placed, f"parts that differ from electronics.md: {listed ^ placed}")
def finish():
    print("\n".join(["PROBLEMS:"] + bad) if bad else "ALL CHECKS PASSED"); sys.exit(bool(bad))
if listed != placed: finish()                                                  # the rest needs every part
note = {r["id"]: r["note"] for r in ROWS if r["kind"] == "part"}
norm = lambda s: s.replace("Ω", "ohm").replace("kohm", "k").replace("µ", "u").replace("k ohm", "k")
for i, (w, v) in table.items():
    if i in placed and i[0] in "RCDFJ" and i != "JP1": need(norm(v).replace(" kohm", " k") in note[i], f"{i}: electronics.md says {v}, boards.csv says {note[i]}")
CIRCUIT = {  # which nets each part joins, copied by hand from pinout.svg and electronics.md
    "F1": {"5V", "5V_F1"}, "F2": {"5V", "5V_F2"}, "C3": {"5V", "GND"}, "R2": {"RING_3V3", "GND"}, "R4": {"RING_OUT", "RING_5V"}, "R3": {"5V_PRIVATE", "LED"},
    "R5": {"SENSE_A", "SENSE"}, "R6": {"SENSE", "GND"}, "R1": {"SERVO_TX", "SERVO_DATA"}, "R7": {"RING_PIN", "RING_3V3"}, "R8": {"SENSE", "SENSE_PIN"},
    "R9": {"BUZZ_PIN", "BUZZ"}, "Q1": {"GND", "5V", "GATE"}, "D3": {"5V", "GATE"}, "R10": {"GATE", "GND"}, "C4": {"GATE", "GND"}, "JP1": {"ARM_DATA", "SERVO_DATA"}}
got = collections.defaultdict(set)
for (b, i, l), n in leads.items(): got[i].add(n)
for i, n in CIRCUIT.items(): need(got[i] == n, f"{i} joins {got[i]}, should join {n}")
POLAR = {("D2", "plain"): "5V_PRIVATE", ("D2", "stripe"): "SENSE_A", ("D1", "plain"): "CAM5V", ("D1", "stripe"): "CAM5V_D", ("C2", "plus"): "5V_HEAD", ("C2", "stripe"): "GND",
    ("D3", "stripe"): "5V", ("D3", "plain"): "GATE", ("Q1", "K"): "GND", ("Q1", "A"): "5V", ("Q1", "G"): "GATE"}
CHIP = dict(zip(map(str, range(1, 15)), "GND RING_3V3 RING_OUT 5V 5V - GND - 5V 5V - 5V 5V 5V".split()))
flat = {(i, l): n for (b, i, l), n in leads.items()}
for k, n in POLAR.items(): need(flat[k] == n, f"{k} is on {flat[k]}, should be on {n}")
for l, n in CHIP.items(): need(flat[("U1", l)] == n.replace("-", "not connected"), f"U1 pin {l} is on {flat[('U1', l)]}, should be {n}")
for r in ROWS:
    if r["net"] == "not connected" and r["kind"] == "part": need(sum(find((r["board"], h)) == find((r["board"], r["holes"])) for h in [k[1] for k in up if k[0] == r["board"]]) == 1, f"{r['id']} pin {r['lead']} should stay free")
# ------------------------------------------------------------------ 4. sizes (largest, mm)
hole = {(r["board"], r["id"], r["lead"]): r["holes"] for r in ROWS if r["kind"] == "part"}; at = lambda b, i, l: xy(b, hole[(b, i, l)])
BODY = []                                                                      # board, name, x0, y0, x1, y1, height above the board
def lying(b, i, l1, l2, length, thick):
    (x0, y0), (x1, y1) = at(b, i, l1), at(b, i, l2); gap = math.dist((x0, y0), (x1, y1)); mx, my = (x0 + x1) / 2, (y0 + y1) / 2
    need(gap >= length + 1.0, f"{i}: only {gap:.1f} mm between its holes"); dx, dy = (length, thick) if y0 == y1 else (thick, length)
    BODY.append((b, i, mx - dx / 2, my - dy / 2, mx + dx / 2, my + dy / 2, thick + .3))
for b, i in (("base", "R2"), ("base", "R3"), ("base", "R4"), ("base", "R5"), ("base", "R6"), ("guard", "R10"), ("head", "R1"), ("head", "R7"), ("head", "R8"), ("head", "R9")): lying(b, i, "1", "2", 6.3, 2.4)
lying("base", "D2", "stripe", "plain", 4.0, 2.0); lying("head", "D1", "stripe", "plain", 5.2, 2.7); lying("guard", "D3", "stripe", "plain", 4.25, 1.9)
for i, wide, t in (("F1", 7.9, 3.1), ("F2", 8.9, 3.1)):                          # Bourns: 13.7 and 14.0 long at most, legs 5.1 apart
    x, y0 = at("base", i, "in"); y1 = at("base", i, "out")[1]; need(abs(abs(y0 - y1) - 5.08) < .01, f"{i}: legs"); m = (y0 + y1) / 2
    BODY.append(("base", i, x - 14.5, m - wide / 2, x - .5, m + wide / 2, t + .6))
(x1, y1), (x8, y8) = at("base", "U1", "1"), at("base", "U1", "8"); BODY.append(("base", "U1", (x1 + x8) / 2 - 9.65, (y1 + y8) / 2 - 3.3, (x1 + x8) / 2 + 9.65, (y1 + y8) / 2 + 3.3, 5.1))
need(all(abs(at("base", "U1", str(p))[0] - at("base", "U1", str(15 - p))[0]) < .01 for p in range(1, 8)) and abs(y8 - y1 - 7.62) < .01, "U1: pins")
(xa, ya), (xb, yb) = at("base", "C3", "1"), at("base", "C3", "2"); BODY.append(("base", "C3", (xa + xb) / 2 - 2.5, ya - 1.4, (xa + xb) / 2 + 2.5, ya + 1.4, 6.0))
(xa, ya), (xb, yb) = at("guard", "C4", "1"), at("guard", "C4", "2"); need(xa == xb and abs(ya - yb - 2 * P) < .01, "C4: legs"); BODY.append(("guard", "C4", xa - 1.4, (ya + yb) / 2 - 2.4, xa + 1.4, (ya + yb) / 2 + 2.4, 6.0))
q = [at("guard", "Q1", l) for l in "KAG"]; need(all(abs(a[1] - b[1] - P) < .01 and a[0] == b[0] for a, b in zip(q, q[1:])) and q[0][0] == X("guard", "e"), "Q1: pin 1 (cathode) toward the back, then anode, then gate, along the right edge")   # legs to the left, marked face up: 1, 2, 3 run from back to front
def socket(i, n, w, up_, down, tall):                                          # KiCad: XH 2.35 on the slot side and 3.4 on the other, EH 2.2 on the open-corner side and 1.6
    a, z = at("head", i, "1"), at("head", i, str(n)); m = (a[0] + z[0]) / 2; BODY.append(("head", i, m - w / 2, a[1] - down, m + w / 2, a[1] + up_, tall))
socket("J1", 4, 12.4, 2.35, 3.4, 9.8); socket("J2", 6, 17.4, 2.35, 3.4, 9.8); socket("J3", 3, 10.0, 2.2, 1.6, 9.0)
need(at("head", "J1", "1")[0] < at("head", "J1", "4")[0] and at("head", "J2", "1")[0] < at("head", "J2", "6")[0] and at("head", "J3", "1")[0] > at("head", "J3", "3")[0], "plug order")
(xa, ya), (xb, yb) = at("head", "C2", "plus"), at("head", "C2", "stripe"); BODY.append(("head", "C2", (xa + xb) / 2 - 4, ya - 4, (xa + xb) / 2 + 4, ya + 4, 11.5))
gauge = {r["id"]: r["gauge_awg"] for r in CONN}
DISC = [(r["board"], r["id"], *xy(r["board"], r["holes"]), WIRE_D[gauge[r["id"]]] / 2) for r in ROWS if r["kind"] == "wire"]
def inside(b, x, y, m=0):
    """Is a disc of radius m (0 = a point) wholly on the board? The outline moved inward by m keeps its shape, with corners rounder by m less."""
    o = BOARD[b]; ax, ay, c, hw, hh = abs(x), abs(y), max(o["corner"] - m, 0), o["w"] / 2 - m, o["h"] / 2 - m
    return ax <= hw + 1e-6 and ay <= hh + 1e-6 and (ax <= hw - c or ay <= hh - c or math.dist((ax, ay), (hw - c, hh - c)) <= c + 1e-6)
def off(B, x, y):                                                              # distance from a point to a body, C2 is round
    if B[1] == "C2": return math.dist((x, y), ((B[2] + B[4]) / 2, (B[3] + B[5]) / 2)) - 4
    return math.hypot(max(B[2] - x, 0, x - B[4]), max(B[3] - y, 0, y - B[5]))
LEAN = .2                                                                      # soft insulation may be pushed aside this much
closest = []
for B in BODY:
    for x, y in itertools.product((B[2], B[4]), (B[3], B[5])): need(inside(B[0], x, y), f"{B[1]} reaches over the edge at {x:.1f}, {y:.1f}")
    need(B[6] <= BOARD[B[0]]["tall"](B[3]), f"{B[1]} is {B[6]} high, too much"); 
    for s in BOARD[B[0]]["screws"]: need(off(B, *s) >= HEAD_R, f"{B[1]} is {off(B, *s):.2f} from a screw")
    for D in DISC:
        if D[0] == B[0]: d = off(B, D[2], D[3]) - D[4]; closest.append((round(d, 2), D[1], B[1])); need(d >= -LEAN, f"wire {D[1]} sits {-d:.2f} mm inside {B[1]}")
    for (b, h), who in used.items():
        if b == B[0] and who[0].split(".")[0] != B[1]: need(off(B, *xy(b, h)) >= .25, f"{who[0]} in {h} is under {B[1]}")
for B, C in itertools.combinations(BODY, 2):
    if B[0] == C[0]:
        gap = max(B[2] - C[4], C[2] - B[4], B[3] - C[5], C[3] - B[5]); closest.append((round(gap, 2), B[1], C[1]))
        if "C2" in (B[1], C[1]):
            c, o = (B, C) if B[1] == "C2" else (C, B); gap = off(o, (c[2] + c[4]) / 2, (c[3] + c[5]) / 2) - 4
        need(gap >= -.02, f"{B[1]} and {C[1]} overlap by {-gap:.2f}")
for D, E in itertools.combinations(DISC, 2):
    if D[0] == E[0]: need(math.dist(D[2:4], E[2:4]) >= D[4] + E[4], f"wires {D[1]} and {E[1]} touch")
for (b, h) in up:                                                              # every hole with solder on it
    x, y = xy(b, h); need(inside(b, x, y, PAD_R), f"{b} {h}: pad over the edge")
    for s in BOARD[b]["screws"]: need(math.dist((x, y), s) >= HEAD_R + PAD_R, f"{b} {h} is only {math.dist((x, y), s):.2f} from a screw")
for D in DISC:
    for s in BOARD[D[0]]["screws"]: need(math.dist(D[2:4], s) >= HEAD_R + D[4], f"wire {D[1]} is under a screw head")
    need(inside(D[0], D[2], D[3], D[4]), f"wire {D[1]} reaches over the edge")
# ------------------------------------------------------------------ 5. thick rails where the big current flows
fat = collections.defaultdict(set)
for r in ROWS:
    if r["kind"] == "bridge" and r["note"].startswith("THICK"): fat[(r["board"], r["net"])] |= set(r["holes"].split())
BIG = {("base", "5V"): "B08 F1.in F2.in", ("base", "5V_HEAD"): "B30 N1 N2", ("base", "GND"): "B10 B27 N3 N4 B16 B18", ("guard", "5V"): "B07 B08 B26 Q1.A", ("guard", "GND"): "B09 B10 B27 Q1.K", ("head", "5V_HEAD"): "J1.1 J1.2 H01 H02 H12 C2.plus J3.2", ("head", "GND"): "J1.3 J1.4 H03 H04 H13 J3.1"}
place = {(k[0], v[0]): k for k, v in used.items()}
for (b, n), ids in BIG.items():
    for i in ids.split(): need((b, i) in place and place[b, i][1] in fat[(b, n)], f"{i} is not on a thick rail")
print(f"{len(placed)} parts, {len(have)} wires in holes, {nwire} wire ends compared, {sum(r['kind'] == 'bridge' for r in ROWS)} bridges, {len(by)} nets")
print("tightest places (mm):", ", ".join(f"{a}-{c} {d}" for d, a, c in sorted(closest)[:8]))
finish()
