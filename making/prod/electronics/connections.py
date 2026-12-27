"""Every wire in Desk Buddy. Writes connections.csv and checks the list like a net list. Run: python connections.py"""
import csv, pathlib, collections
HERE = pathlib.Path(__file__).parent
COLS = ["id", "from_part", "from_pin", "to_part", "to_pin", "signal", "voltage", "gauge_awg", "colour", "length_mm",
        "connector", "crosses_neck", "basis_and_note"]
R = []
def w(*a): R.append(dict(zip(COLS, a, strict=True)))
L = "Length assumed. "
# ---------------------------------------------------------------- base, 12 V
w("B01", "Wall supply (Raspberry Pi 27 W)", "USB-C plug", "HUSB238", "USB-C socket", "12 V IN", "5 V at first, then 12 V", "supply's own cable", "white or black", "its own", "USB-C", "no", "Vendor: supply offers 12 V, 2.25 A")
w("B02", "HUSB238", "terminal +", "Fuse F3 (3 A)", "one end", "12V_RAW", "12 V", "22", "grey", 40, "screw terminal / solder + heat-shrink", "no", L + "F3 sits in the wire, under heat-shrink. Nothing else goes under this screw")
w("B28", "Fuse F3 (3 A)", "other end", "Heat cut-out K1", "lead 1", "12V_F3", "12 V", "supplied", "its own lead", 70, "solder + heat-shrink", "no", "The cut-out's own lead (70 or 100 mm, shop pages). Either lead is lead 1")
w("B29", "Heat cut-out K1", "lead 2", "Pololu D24V50F5", "VIN", "12V", "12 V", "supplied", "its own lead", 70, "solder", "no", "The cut-out's own lead. B04 joins it in the same soldered splice")
w("B03", "HUSB238", "terminal -", "Pololu D24V50F5", "GND, one hole", "GND", "0 V", "22", "black", 70, "screw terminal / solder", "no", L + "Shares the - screw with B06")
w("B04", "Heat cut-out K1", "lead 2", "Privacy switch", "side 1, middle", "12V", "12 V", "22", "grey", 170, "soldered splice / solder + heat-shrink", "no", L + "So the microphone board is behind F3 and K1 too")
w("B05", "Privacy switch", "side 1, LIVE", "Microphone board", "12 V screw terminal +", "12V_LIVE", "12 V in LIVE, 0 V in PRIVATE", "22", "grey, with a paper label LIVE at both ends", 110, "solder + heat-shrink / screw terminal", "no", L + "Dead in PRIVATE")
w("B06", "HUSB238", "terminal -", "Microphone board", "12 V screw terminal -", "GND", "0 V", "22", "black", 130, "screw terminals", "no", L + "Sound current returns here, not through the neck")
# ---------------------------------------------------------------- base, 5 V
# The regulator has five holes in one row: EN, VIN, GND, GND, VOUT (Pololu). One wire goes in each; EN stays empty.
G = "Guard board"
w("B07", "Pololu D24V50F5", "VOUT", G, "5 V rail", "5V", "5 V", "22", "red", 40, "solder", "no", L + "Its only 5 V hole, so one wire carries it all")
w("B09", "Pololu D24V50F5", "GND, other hole", G, "GND rail", "GND", "0 V", "22", "black", 40, "solder", "no", L)
w("B08", G, "5 V rail", "Base board", "5 V rail", "5V", "5 V", "22", "red", 70, "solder", "no", L + "For everything in the base")
w("B10", G, "GND rail", "Base board", "GND rail", "GND", "0 V", "22", "black", 70, "solder", "no", L + "Beside B27")
w("B27", G, "GND rail", "Base board", "GND rail", "GND", "0 V", "22", "black", 70, "solder", "no", L + "Beside B10")
w("B26", G, "5 V rail", "Fuse F4 (4 A)", "one end", "5V", "5 V", "22", "red", 35, "solder + heat-shrink", "no", L + "F4 sits in the wire, under heat-shrink")
w("B30", "Fuse F4 (4 A)", "other end", "Base board", "head's 5 V pads", "5V_HEAD", "5 V", "22", "red", 35, "solder + heat-shrink / solder", "no", L + "Feeds only N1 and N2, so everything in the head")
w("B11", "Base board", "fuse F1 (0.5 A), far end", "Privacy switch", "side 2, middle", "5V_F1", "5 V", "22", "red", 90, "solder + heat-shrink", "no", L + "F1 is fed from the 5 V rail")
w("B12", "Privacy switch", "side 2, PRIVATE", "Base board", "red-light corner (R3 and D2)", "5V_PRIVATE", "0 V in LIVE, 5 V in PRIVATE", "26", "white", 90, "solder + heat-shrink", "no", L)
w("B13", "Base board", "R3 330 ohm, far end", "Red light", "long leg (+)", "LED", "about 2 V in PRIVATE", "26", "white", 80, "solder + heat-shrink", "no", L + "About 9 mA (calculated)")
w("B14", "Red light", "short leg (-)", "Base board", "GND rail", "GND", "0 V", "26", "black", 80, "solder + heat-shrink", "no", L)
w("B15", "Base board", "5 V rail", "Fuse F5 (0.5 A)", "one end", "5V", "5 V", "22", "red", 45, "solder / solder + heat-shrink", "no", L + "F5 sits in the wire, under heat-shrink")
w("B31", "Fuse F5 (0.5 A)", "other end", "Light ring", "+5V", "5V_RING", "5 V", "22", "red", 65, "solder + heat-shrink / solder", "no", L + "470 uF capacitor sits at this spot, stripe to GND")
w("B16", "Base board", "GND rail", "Light ring", "GND", "GND", "0 V", "22", "black", 80, "solder", "no", L)
w("B17", "Base board", "R4 330 ohm (level shifter pin 3)", "Light ring", "data in (follow the arrow)", "RING_5V", "5 V pulses", "26", "blue", 80, "solder", "no", L)
w("B18", "Base board", "GND rail", "Arm plug (spare)", "pin 1", "GND", "0 V", "22", "black", 100, "3-pin JST EH", "no", L + "Behind the cover; nothing plugged in today")
w("B19", "Base board", "fuse F2 (1.1 A), far end", "Arm plug (spare)", "pin 2", "5V_F2", "5 V", "22", "red", 100, "3-pin JST EH", "no", L + "F2 is fed from the 5 V rail")
w("B20", "Wire N10", "splice", "Arm plug (spare)", "pin 3", "ARM_DATA", "3.3 V signal, unused", "30", "yellow", 100, "3-pin JST EH", "no", L + "Its other end stays open in the head")
# ---------------------------------------------------------------- base, sound
w("B21", "Wire N5", "splice", "Microphone board", "USB-C, D+", "USB_MIC_DP", "USB data", "30", "green", 120, "USB-C plug (Adafruit 5978)", "no", L + "Twisted with B22")
w("B22", "Wire N6", "splice", "Microphone board", "USB-C, D-", "USB_MIC_DM", "USB data", "30", "white", 120, "USB-C plug (Adafruit 5978)", "no", L)
w("B23", "Microphone board", "USB-C, GND", "Base board", "GND rail", "GND", "0 V", "30", "black", 120, "USB-C plug (Adafruit 5978)", "no", L + "NO red wire: the plug's VBUS pad stays empty, see X1")
w("B24", "Microphone ring", "24-pin socket", "Microphone board", "24-pin socket", "MIC_FLAT", "low, from the board", "flat cable", "flat", "supplied", "24-pin flat cable", "no", "Vendor cable")
w("B25", "Microphone board", "speaker pads", "Speaker", "its two wires", "SPEAKER", "sound, up to about 12 V", "supplied", "its own two wires", 200, "solder to the pads beside the speaker socket", "no", "Vendor: Same Sky L200 = 200 mm, bare ends. Seeed keeps solder pads for this")
# ---------------------------------------------------------------- neck
for n, (net, col) in enumerate((("5V_HEAD", "red"), ("5V_HEAD", "red"), ("GND", "black"), ("GND", "black")), 1):
    w(f"N{n}", "Base board", "head's 5 V pads" if net == "5V_HEAD" else "GND rail", "Head board", f"J1 pin {n}", net, "5 V" if net == "5V_HEAD" else "0 V", "22", col, 450, "soldered below / JST XH 4-pin above", "YES", "Length assumed")
w("N5", "Wire B21 (microphone board D+)", "splice", "Head board", "J2 pin 5", "USB_MIC_DP", "USB data", "30", "green", 450, "soldered splice / JST XH 6-pin above", "YES", L + "Twist with N6, about one turn a centimetre")
w("N6", "Wire B22 (microphone board D-)", "splice", "Head board", "J2 pin 6", "USB_MIC_DM", "USB data", "30", "white", 450, "soldered splice / JST XH 6-pin above", "YES", L)
w("N7", "Privacy switch", "side 2, LIVE", "Head board", "J2 pin 1", "CAM5V", "5 V in LIVE, 0 V in PRIVATE", "26", "orange", 450, "solder / JST XH 6-pin above", "YES", L + "Dead in PRIVATE. Behind fuse F1")
w("N8", "Head board", "J2 pin 3", "Base board", "level shifter pin 2 (10 k to GND here)", "RING_3V3", "3.3 V pulses", "30", "blue", 450, "JST XH 6-pin above / solder", "YES", L)
w("N9", "Base board", "sense point (between R5 10 k and R6 22 k)", "Head board", "J2 pin 2", "SENSE", "0 V in LIVE, about 3.1 V in PRIVATE", "30", "purple", 450, "solder / JST XH 6-pin above", "YES", L + "Voltage calculated")
w("N10", "Wire B20 (arm plug pin 3)", "splice", "Head board", "J2 pin 4", "ARM_DATA", "3.3 V signal, unused", "30", "yellow", 450, "soldered splice / JST XH 6-pin above", "YES", "Needed by the arm plug. Link JP1 on the head board stays open")
# ---------------------------------------------------------------- head, computer header (one 2 x 10 plug, hole 7 blocked)
H = "2 x 10 housing (Pololu 1917), hole 7 blocked"
HL = "Half of a ready-crimped ribbon lead (Pololu 4575, 150 mm cut in two). Its page does not list the ten colours: usual rainbow assumed"
w("H01", "Head board", "5 V rail", "CM5-NANO-B", "header pin 2", "5V_HEAD", "5 V", "26", "red", 75, H, "no", HL)
w("H02", "Head board", "5 V rail", "CM5-NANO-B", "header pin 4", "5V_HEAD", "5 V", "26", "red", 75, H, "no", HL)
w("H03", "Head board", "GND rail", "CM5-NANO-B", "header pin 6", "GND", "0 V", "26", "black", 75, H, "no", HL)
w("H04", "Head board", "GND rail", "CM5-NANO-B", "header pin 9", "GND", "0 V", "26", "black", 75, H, "no", HL)
w("H05", "CM5-NANO-B", "header pin 8 (GPIO 14, TX)", "Head board", "R1 1 k, to the servo line", "SERVO_TX", "3.3 V signal", "26", "brown", 75, H, "no", HL)
w("H06", "CM5-NANO-B", "header pin 10 (GPIO 15, RX)", "Head board", "servo line, direct", "SERVO_DATA", "3.3 V signal", "26", "yellow", 75, H, "no", HL)
w("H07", "Head board", "R8 1 k, from J2 pin 2", "CM5-NANO-B", "header pin 11 (GPIO 17)", "SENSE_PIN", "0 or about 3.1 V", "26", "purple", 75, H, "no", HL)
w("H08", "CM5-NANO-B", "header pin 19 (GPIO 10, SPI)", "Head board", "R7 330 ohm, to J2 pin 3", "RING_PIN", "3.3 V pulses", "26", "blue", 75, H, "no", HL)
w("H09", "CM5-NANO-B", "header pin 12 (GPIO 18)", "Head board", "R9 330 ohm", "BUZZ_PIN", "3.3 V tone", "26", "white", 75, H, "no", HL)
w("H10", "Head board", "R9 330 ohm, far end", "Buzzer (piezo type)", "either leg", "BUZZ", "3.3 V tone", "26", "white", 60, "solder", "no", L)
w("H11", "Buzzer (piezo type)", "other leg", "Head board", "GND rail", "GND", "0 V", "26", "black", 60, "solder", "no", L)
# ---------------------------------------------------------------- head, screen
w("H12", "Head board", "5 V rail", "Screen", "Power micro-USB, 5 V", "5V_HEAD", "5 V", "22", "red", 180, "solder / Adafruit 1826 plug without its shell", "no", L + "Vendor: 5 V, 440 mA")
w("H13", "Head board", "GND rail", "Screen", "Power micro-USB, GND", "GND", "0 V", "22", "black", 180, "solder / Adafruit 1826 plug without its shell", "no", L + "Only the two outer contacts of the plug are used")
w("H14", "CM5-NANO-B", "mini HDMI", "Screen", "HDMI", "HDMI", "picture", "flat ribbon", "flat", 200, "Waveshare DIY parts 22623 + ribbon 14721 + 14527", "no", "Vendor: 200 mm. Its makers state no resolution limit: test at full resolution on the bench")
w("H15", "USB hub", "port 1, D+", "Screen", "Touch micro-USB, D+", "USB_TOUCH_DP", "USB data", "30", "green", 180, "solder / Adafruit 1826 plug", "no", L)
w("H16", "USB hub", "port 1, D-", "Screen", "Touch micro-USB, D-", "USB_TOUCH_DM", "USB data", "30", "white", 180, "solder / Adafruit 1826 plug", "no", L)
w("H17", "USB hub", "port 1, GND", "Screen", "Touch micro-USB, GND", "GND", "0 V", "30", "black", 180, "solder / Adafruit 1826 plug", "no", L + "NO red wire: leave the plug's 5 V contact empty, see test T3")
# ---------------------------------------------------------------- head, USB hub, camera
PLUG = "Adafruit 1827 plug without its shell / solder"
w("H18", "CM5-NANO-B", "USB-A, 5 V", "USB hub", "USBHOST hole 5V", "USB_UP_5V", "5 V", "30", "red", 150, PLUG, "no", L + "The only USB link in the robot that has a red wire. Carries about 0.15 A")
w("H34", "CM5-NANO-B", "USB-A, D+", "USB hub", "USBHOST hole D+", "USB_UP_DP", "USB data", "30", "green", 150, PLUG, "no", L + "Twisted with H35")
w("H35", "CM5-NANO-B", "USB-A, D-", "USB hub", "USBHOST hole D-", "USB_UP_DM", "USB data", "30", "white", 150, PLUG, "no", L)
w("H36", "CM5-NANO-B", "USB-A, GND", "USB hub", "USBHOST hole GND", "GND", "0 V", "30", "black", 150, PLUG, "no", L + "The hub's own USB-C socket is the same input: never use both")
w("H19", "USB hub", "port 2, D+", "Head board", "J2 pin 5", "USB_MIC_DP", "USB data", "30", "green", 100, "solder", "no", L + "Twisted with H20")
w("H20", "USB hub", "port 2, D-", "Head board", "J2 pin 6", "USB_MIC_DM", "USB data", "30", "white", 100, "solder", "no", L)
w("H21", "USB hub", "port 2, GND", "Head board", "GND rail", "GND", "0 V", "26", "black", 100, "solder", "no", L)
w("H22", "USB hub", "port 3, D+", "Camera (XIAO)", "USB-C, D+", "USB_CAM_DP", "USB data", "30", "green", 120, "solder / USB-C plug (Adafruit 5978)", "no", L)
w("H23", "USB hub", "port 3, D-", "Camera (XIAO)", "USB-C, D-", "USB_CAM_DM", "USB data", "30", "white", 120, "solder / USB-C plug (Adafruit 5978)", "no", L)
w("H24", "USB hub", "port 3, GND", "Camera (XIAO)", "USB-C, GND", "GND", "0 V", "30", "black", 120, "solder / USB-C plug (Adafruit 5978)", "no", L + "NO red wire. The plug's VBUS pad is LIVE from inside the XIAO (its 5V pin is the same wire): cover it")
w("H25", "Head board", "D1 1N5817, stripe end (from J2 pin 1)", "Camera (XIAO)", "pin 5V", "CAM5V_D", "about 4.1 to 4.7 V in LIVE, 0 V in PRIVATE", "26", "orange", 120, "solder", "no", L + "Dead in PRIVATE. Voltage calculated")
w("H26", "Camera (XIAO)", "pin GND", "Head board", "GND rail", "GND", "0 V", "26", "black", 120, "solder", "no", L)
# ---------------------------------------------------------------- head, servos
S1, S2 = "servo's own cable, 3-pin JST EH", "servo's own cable, 3-pin JST EH"
for n, (net, col, v) in enumerate((("GND", "black", "0 V"), ("5V_HEAD", "red", "5 V"), ("SERVO_DATA", "grey", "3.3 V signal")), 1):
    w(f"H{26+n}", "Head board", f"servo socket J3 pin {n}", "Tilt servo (ID 2)", f"socket A pin {n}", net, v, "21 (Vendor)", "supplied", 180, S1, "no", "Pin order from ROBOTIS: 1 GND, 2 VDD, 3 DATA")
for n, (net, col, v) in enumerate((("GND", "black", "0 V"), ("5V_HEAD", "red", "5 V"), ("SERVO_DATA", "grey", "3.3 V signal")), 1):
    w(f"H{29+n}", "Tilt servo (ID 2)", f"socket B pin {n}", "Pan servo (ID 1)", f"socket A pin {n}", net, v, "21 (Vendor)", "supplied", 180, S2, "no", "The pan servo sits in the neck and turns with the head")
w("H33", "Cooler (fan)", "4-pin plug", "CM5-NANO-B", "fan plug", "FAN", "5 V and speed signal", "supplied", "supplied", 125, "4-pin JST SH", "no", "Waveshare CM5-FAN-3007-B-5V, 4 wires, 125 mm (Vendor); plug type not named there")
# ---------------------------------------------------------------- fallback, not part of the build
w("X1", "Privacy switch", "side 2, LIVE (same point as N7)", "Microphone board", "USB-C plug, VBUS pad, through 10 k", "VBUS_SENSE", "up to 5 V in LIVE, 0 V in PRIVATE", "30", "orange", 120,
  "solder", "no", "DO NOT FIT unless test T4b fails. Passes 0.5 mA at most (calculated)")
for r in R: r["length_mm"] = str(r["length_mm"])

with open(HERE / "connections.csv", "w", newline="", encoding="utf-8-sig") as f:
    c = csv.DictWriter(f, COLS); c.writeheader(); c.writerows(R)

# ---------------------------------------------------------------- checks
ids = [r["id"] for r in R]; assert len(ids) == len(set(ids)), "an id is used twice"
neck = [r for r in R if r["crosses_neck"] == "YES"]
assert len(neck) == 10, len(neck)
# Join every wire end that shares a net name; a pin may belong to one net only.
pins = collections.defaultdict(set)
for r in R:
    if r["id"] == "X1": continue
    for side in ("from", "to"):
        pins[(r[side + "_part"], r[side + "_pin"])].add(r["signal"])
bad = {p: s for p, s in pins.items() if len(s) > 1}
assert not bad, bad
# 5 V may never reach the plug of a switched board, or the touch plug.
ALLOWED = {"Microphone board": {"12V_LIVE"}, "Camera (XIAO)": {"CAM5V_D"}, "Screen": {"5V_HEAD"}}
POWER = {"12V", "12V_RAW", "12V_F3", "12V_LIVE", "5V", "5V_HEAD", "5V_RING", "5V_F1", "5V_F2", "5V_PRIVATE", "CAM5V", "CAM5V_D", "USB_UP_5V"}
# Only colours that the chosen wire kits really contain (22 and 30 AWG: BNTECHGO kits, 26 AWG: Adafruit rolls and the Pololu ribbon).
SOLD = {"22": {"red", "black", "yellow", "brown", "grey"}, "26": {"black", "white", "blue", "orange"},
        "30": {"red", "black", "white", "blue", "green", "yellow", "brown", "pink", "purple", "orange"}}
RIBBON = {"black", "brown", "red", "orange", "yellow", "green", "blue", "purple", "grey", "white"}
for r in R:
    c, g = r["colour"].split(",")[0], r["gauge_awg"]
    assert g not in SOLD or c in (RIBBON if r["connector"] == H else SOLD[g]), (r["id"], g, c)
lead = collections.Counter(r["colour"] for r in R if r["connector"] == H); assert max(lead.values()) <= 2, lead    # one ribbon gives two leads of each colour
for part, ok in ALLOWED.items():
    got = {r["signal"] for r in R if part in (r["from_part"], r["to_part"])} & POWER
    assert got == ok, (part, got)
# Every 12 V user sits behind the fuse and the heat cut-out, and every 5 V wire into the neck behind a fuse.
raw = [r["id"] for r in R if r["signal"] == "12V_RAW"]; assert raw == ["B02"], raw
assert {r["id"] for r in R if r["signal"] == "12V_F3"} == {"B28"} and not any("12V" in r["signal"] and {"Base board", G} & {r["from_part"], r["to_part"]} for r in R), "12 V may not reach a soldered board"
assert all(r["signal"] != "5V" for r in neck), "an unfused 5 V wire in the neck"
one = collections.Counter((r[s + "_part"], r[s + "_pin"]) for r in R for s in ("from", "to") if r[s + "_part"].startswith("Pololu")); assert max(one.values()) == 1 and len(one) == 4, one
print(len(R) - 1, "wires and one fallback;", len(neck), "cross the neck;", len(pins), "ends; checks passed")
total = collections.Counter()
for r in R:
    if r["length_mm"].isdigit() and r["gauge_awg"].isdigit() and r["connector"] != H: total[(r["gauge_awg"], r["colour"].split(",")[0])] += int(r["length_mm"])
for k, v in sorted(total.items()): print("  AWG", *k, f"{v/1000:.2f} m")
