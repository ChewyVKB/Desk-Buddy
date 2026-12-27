"""power.svg: the power tree with currents. All numbers come from budget.json (run budget.py first)."""
import json, pathlib
from svgkit import Sheet
B = json.loads((pathlib.Path(__file__).parent / "budget.json").read_text(encoding="utf-8")); L, K = B["loads"], B["cases"]
V12, V5, CAM, INK, SOFT = "#8A94A3", "#D62F2F", "#F07C12", "#1F2430", "#4A5160"
s = Sheet(1560, 1120, "Desk Buddy power tree")
s.text(30, 56, "Where the power goes", 32, bold=True, kind="head")
s.text(30, 88, "Amps on each branch. Calculated, nothing measured yet.", 20, fill=SOFT)
N, W = 1262, 1444
s.rect(N - 86, 24, 172, 1000 - 24, "#F4F6F9", "none", 0, 18); s.rect(W - 92, 24, 184, 1000 - 24, "#FDECEC", "none", 0, 18)
s.text(N, 54, "Normal", 23, "middle", bold=True, kind="head"); s.text(N, 80, "talking, looking", 20, "middle", SOFT)
s.text(W, 54, "Worst", 23, "middle", bold=True, kind="head"); s.text(W, 80, "all limits at once", 20, "middle", SOFT)
X, BW = 880, 280
def row(y, name, sub, a, b, dash="", fill="#fff", stroke="#9AA3B2"):
    s.box(X, y, BW, 62, name, [sub], tsize=22, dash=dash, fill=fill, stroke=stroke)
    s.text(N, y + 39, a, 23, "middle", bold=True); s.text(W, y + 39, b, 23, "middle", bold=True)
amp = lambda k, i: f"{L[k]['amps'][i]:.2f} A"
# --- wires
s.wire([(190, 205), (400, 205)], V12, 10)
s.wire([(560, 170), (580, 170), (580, 141), (600, 141)], V12, 7); s.wire([(790, 141), (880, 141)], V12, 7, glow="#FFE3C2")
s.wire([(480, 260), (480, 318), (130, 318), (130, 372)], V12, 9)
s.wire([(230, 426), (590, 426)], V5, 10)
for y in (257, 405): s.wire([(612, y), (880, y)], V5, 6)
s.wire([(612, 331), (700, 331)], V5, 6); s.wire([(800, 331), (880, 331)], CAM, 6, glow="#FFE3C2")
s.wire([(612, 479), (880, 479)], V5, 6, dash="10 7")
for y in (640, 714, 788, 862): s.wire([(612, y), (880, y)], V5, 6 if y != 640 else 8)
# --- rails
s.wire([(601, 500), (601, 620)], V5, 12, casing=False)
s.rect(588, 226, 26, 284, "#D62F2F", "#8E1B1B", 1.5, 8); s.rect(588, 608, 26, 286, "#D62F2F", "#8E1B1B", 1.5, 8)
# --- boxes
s.box(30, 150, 160, 110, "Wall supply", ["12 V, 2.25 A", "27 W at most"], tsize=22); s.box(215, 150, 160, 110, "HUSB238", ["asks for 12 V", "and 2 A (24 W)"], tsize=22)
s.box(400, 150, 160, 110, "F3 and K1", ["slow fuse, 3 A;", "cut-out, 75 °C"], tsize=22, fill="#E9F7EE", stroke="#1E9E57")
s.box(290, 372, 220, 108, "Guard board", ["shorts 5 V if it ever", "climbs above 6.3 V"], tsize=22, fill="#E9F7EE", stroke="#1E9E57")
s.box(30, 372, 200, 108, "Pololu", ["12 V to 5 V, 5 A", f"heat: {K['normal']['reg_heat_w']:.0f} to {K['limits']['reg_heat_w']:.0f} W"])
s.box(600, 108, 190, 66, "Switch, side 1", ["12 V only in LIVE"], fill="#FDECEC", stroke="#D88", tsize=21)
s.box(662, 233, 176, 48, "Fuse F5, 0.5 A", [], tsize=20, fill="#E9F7EE", stroke="#1E9E57")
s.box(546, 527, 110, 60, "Fuse F4", ["4 A"], tsize=20, fill="#E9F7EE", stroke="#1E9E57")
s.box(662, 300, 176, 62, "Fuse F1, 0.5 A", ["switch, side 2"], fill="#FDECEC", stroke="#D88", tsize=20)
s.box(662, 448, 176, 62, "Fuse F2, 1.1 A", ["arm plug"], tsize=20, dash="7 5")
s.text(576, 346, "Base", 21, "end", bold=True, kind="head"); s.text(576, 370, "5 V rail", 20, "end", SOFT)
s.text(576, 640, "Head", 21, "end", bold=True, kind="head"); s.text(576, 666, "5 V rail", 20, "end", SOFT)
s.text(676, 552, "Neck: 2 × 22 AWG for 5 V, 2 × for GND", 20, bold=True)
s.text(676, 580, f"loses {K['normal']['drop_mv']['22 AWG']/1000:.2f} V normally, {K['limits']['drop_mv']['22 AWG']/1000:.2f} V at worst", 20, fill=SOFT)
s.text(N, 566, f"{K['normal']['neck_a']:.2f} A", 23, "middle", "#B32020", True); s.text(W, 566, f"{K['limits']['neck_a']:.2f} A", 23, "middle", "#B32020", True)
mic = [f"{K[c]['mic_w']/12:.2f} A at 12 V" for c in ("normal", "limits")]
row(110, "Microphones, speaker", "12 V, loudness capped", *mic, fill="#FFF4E6", stroke=CAM)
row(226, "Light ring", "70 lights, brightness 0.25", amp("ring", 0), amp("ring", 1))
row(300, "Camera", "0.35 A peak (Seeed)", amp("camera", 0), amp("camera", 1), fill="#FFF4E6", stroke=CAM)
row(374, "Red light, chips", "small", amp("small", 0), amp("small", 1))
row(448, "Future arm", "no spare watts, see notes", "0", "0", dash="7 5")
both = lambda i: f"{L['cm5']['amps'][i] + L['fan']['amps'][i]:.2f} A"
row(609, "Computer and fan", f"1.8 GHz; fan {L['fan']['amps'][1]:.2f} A assumed", both(0), both(1))
row(683, "Screen", "5 V, 0.44 A (Waveshare)", amp("screen", 0), amp("screen", 1))
row(757, "Two servos", "0.30 A + 0.60 A allowed", amp("servos", 0), amp("servos", 1))
row(831, "USB hub and touch", "0.15 A (assumed)", amp("hub", 0), amp("hub", 1))
# --- totals
def total(y, name, a, b):
    s.text(1160, y, name, 22, "end", bold=True, kind="head"); s.text(N, y, a, 24, "middle", INK, True); s.text(W, y, b, 24, "middle", INK, True)
s.raw('<path d="M640 912H1536" stroke="#9AA3B2" stroke-width="2"/>')
total(946, "Whole 5 V rail, of 5 A", f"{K['normal']['rail_a']:.2f} A", f"{K['limits']['rail_a']:.2f} A")
total(982, "From the wall supply, of 27 W", f"{K['normal']['total_w']:.1f} W", f"{K['limits']['total_w']:.1f} W")
s.note(30, 560, 440, 190, ["The four limits, all set by software:", "1. Computer at 1.8 GHz", "2. Servos: pan 0.30 A, tilt 0.60 A,", "    also stored inside each servo", "3. Light ring at brightness 0.25", "4. Speaker at 2 W, half its rating"], fill="#EEF6FF", stroke="#2470D8")
s.note(30, 775, 440, 219, ["With looser limits, as first planned,", f"the same moment needs {K['old']['total_w']:.1f} W: more than", "the supply can give.", "", "If every limit failed and both servos jammed,", f"the rail would need {K['failure']['rail_a']:.1f} A. The regulator", "would cut back and the robot may restart."], fill="#FFF4E6")
s.text(30, 1048, "12 V feeds only the microphone board and the regulator. Orange glow: cut by the privacy switch. Line colours are the real wire colours.", 20)
s.text(30, 1078, "Worst = every part at its limit in the same second, regulator 90 % efficient (Pololu: 85 to 95 %). At 85 % it is " + f"{K['limits']['total_w_at_85']:.1f} W.", 20)
s.text(30, 1106, f"Worst is {K['limits']['total_12v_a']:.2f} A at 12 V. The HUSB238 asks for 2 A and the supply can give 2.25 A. Test T11 checks it.", 20, fill=SOFT)
s.save("power")
