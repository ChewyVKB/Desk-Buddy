"""Power budget for Desk Buddy. Every number the design notes and power.svg quote comes from here. Run: python budget.py"""
import json, pathlib
HERE = pathlib.Path(__file__).parent
MOHM_PER_M = {20: 33.3, 22: 53.0, 24: 84.2, 26: 134.0, 30: 339.0}   # copper at 20 C, standard AWG table
NECK_M = 0.45                                                        # length of each neck wire (assumed, old guide)
CONTACT = 0.020                                                      # ohm, JST XH contact after ageing (JST: 10 new, 20 aged)
LEDS, LED_A = 70, 12.0 / 160 / 5                                     # Waveshare strip: 12 W/m, 160 lights/m -> A per light, all white
LED_IDLE = 0.0006                                                    # A per dark light (assumed, usual WS2812B)
EFF = 0.90                                                           # Pololu says 85 to 95 %
MIC_W, AMP_EFF = 1.2, 0.85                                           # board electronics and amplifier (assumed)
F3_OHM, F4_OHM, F5_OHM = 0.038 * 1.2, 0.020 * 1.2, 1.137 * 1.2      # Littelfuse 473, cold values at 3, 4 and 0.5 A; a fifth more when warm (assumed)
K1_OHM = 0.050                                                       # heat cut-out, at most (KSD9700 sheets)

def base_drop(rail, head):
    """Lost between the regulator and the neck wires: B07, B26, F4, B30 and back through B10 + B27, B09."""
    m = MOHM_PER_M[22] / 1000
    return rail * m * .04 + head * (m * .07 + F4_OHM) + head * m * .07 / 2 + rail * m * .04

def ring(brightness): return LEDS * (LED_A * brightness + LED_IDLE)

# amps on the 5 V rail:        normal  limits   old     failure
LOADS = [
    ("cm5",    "Computer",              0.84, 1.24, 1.54, 1.54, "neck"),
    ("fan",    "Fan",                   0.10, 0.22, 0.22, 0.22, "neck"),   # Waveshare publishes 0.2 +-0.02 A for the sister fan CM5-FAN-3007-5V, nothing for the B type
    ("hub",    "USB hub + touch",       0.10, 0.15, 0.15, 0.15, "neck"),
    ("screen", "Screen",                0.44, 0.44, 0.44, 0.44, "neck"),
    ("servos", "Two servos",            0.15, 0.90, 1.15, 2.94, "neck"),
    ("ring",   "Light ring",            ring(.10), ring(.25), ring(.35), ring(1.0), "base"),
    ("camera", "Camera",                0.14, 0.35, 0.35, 0.35, "camera wire"),
    ("small",  "Red light, chips",      0.01, 0.02, 0.02, 0.02, "base"),
]
SPEAKER_W = (0.5, 2.0, 4.0, 4.0)
NAMES = ("normal", "limits", "old", "failure")

def drop(amps, awg, wires=2, head_contacts=1):
    wire = MOHM_PER_M[awg] / 1000 * NECK_M / wires
    return amps * 2 * (wire + head_contacts * CONTACT / wires)          # there and back

out = {"loads": {k: dict(name=n, amps=[round(v, 3) for v in vals]) for k, n, *vals, _ in LOADS}, "cases": {}}
for i, case in enumerate(NAMES):
    rail = sum(row[2 + i] for row in LOADS)
    head = sum(row[2 + i] for row in LOADS if row[6] == "neck")
    in12 = rail * 5 / EFF
    mic = MIC_W + SPEAKER_W[i] / AMP_EFF
    out["cases"][case] = dict(rail_a=round(rail, 2), rail_w=round(rail * 5, 1), neck_a=round(head, 2), reg_in_w=round(in12, 1),
        reg_heat_w=round(in12 - rail * 5, 1), mic_w=round(mic, 1), total_w=round(in12 + mic, 1), total_12v_a=round((in12 + mic) / 12, 2),
        total_w_at_85=round(rail * 5 / .85 + mic, 1))
    out["cases"][case]["drop_mv"] = {f"{g} AWG": round(1000 * drop(head, g)) for g in (22, 24, 26)}
    out["cases"][case]["base_drop_mv"] = round(1000 * base_drop(rail, head)); a12 = (in12 + mic) / 12
    out["cases"][case]["f3_k1_drop_mv"], out["cases"][case]["k1_heat_w"] = round(1000 * a12 * (F3_OHM + K1_OHM)), round(a12 ** 2 * K1_OHM, 2)
    out["cases"][case]["drop_mv_one_wire_broken_22"] = round(1000 * drop(head, 22, 1))
c = out["cases"]["limits"]
out["head_volts_limits"] = {g: {f"regulator {v}": round(v - base_drop(c["rail_a"], c["neck_a"]) - drop(c["neck_a"], g), 2) for v in (5.0, 4.8)} for g in (22, 24, 26)}
o = out["cases"]["old"]
out["head_volts_old"] = {g: {f"regulator {v}": round(v - base_drop(o["rail_a"], o["neck_a"]) - drop(o["neck_a"], g), 2) for v in (5.0, 4.8)} for g in (22, 24, 26)}
# failure, but with the limit stored inside each servo (0.30 + 0.60 A)
out["failure_with_stored_servo_limit_a"] = round(out["cases"]["failure"]["rail_a"] - 2.94 + 0.90, 2)
out["ring_full_white_a"], out["ring_len_mm"] = round(ring(1), 2), LEDS / 160 * 1000
# camera wire: fuse, 26 AWG wire, diode
cam = .347
out["camera_pin_v"] = {f"regulator {v}": round(v - cam * (1.17 + MOHM_PER_M[26] / 1000 * NECK_M) - .40 - drop(c["neck_a"], 22) / 2, 2) for v in (5.0, 4.8)}
# sense line: 5 V -> 1N4148 -> 10 k -> (sense) -> 22 k -> GND ; the pin's own pull-down of about 50 k may be on at start
def sense(v, vf, pull=None):
    low = 22e3 if pull is None else 22e3 * pull / (22e3 + pull)
    return round((v - vf) * low / (low + 10e3), 2)
out["sense_v"] = dict(usual=sense(5.0, .5), highest=sense(5.2, .35), lowest=sense(4.8, .6), with_pull_down=sense(4.8, .6, 50e3))
out["old_sense_led_ma_if_pin_high"] = round((3.3 - 1.8) / (1800 + 330) * 1000, 2)
out["red_led_ma"] = round((5 - 2.0) / 330 * 1000, 1)
out["servo_stall_heat_w"] = {"0.30 A": round(.3**2 * 5 / 1.47, 2), "0.60 A": round(.6**2 * 5 / 1.47, 2), "1.47 A": round(1.47 * 5, 1)}
out["servo_torque_nm"] = {"0.30 A": round(.52 / 1.47 * .3, 2), "0.60 A": round(.52 / 1.47 * .6, 2)}
import math
old = 4 * 1.5**2 + 5 * .8**2; new = 4 * 1.7**2 + 1.5**2 + 5 * .8**2
out["bundle_mm"] = dict(old_nine=round(math.sqrt(old / .65), 1), new_ten=round(math.sqrt(new / .65), 1))
h, v = 1440 + 10 + 10 + 140, 2560 + 11 + 2 + 2
out["screen"] = dict(h_total=h, v_total=v, hz=round(206e6 / h / v, 2), line_khz=206e6 / h / 1000, gbit_per_lane=2.06)
# header plug: ready-crimped 26 AWG leads, two for 5 V and two for GND, 75 mm each (half of a 150 mm ribbon)
i = sum(row[3] for row in LOADS if row[0] in ("cm5", "fan", "hub"))
out["header"] = {f"{mm} mm": dict(amps=round(i, 2), per_lead=round(i / 2, 2), wire_mv=round(1000 * i * MOHM_PER_M[26] / 1000 * mm / 1000),
                 contacts_mv_if_20_mohm=round(1000 * i * CONTACT)) for mm in (75, 90)}
out["computer_volts_limits"] = {v: round(v - base_drop(c["rail_a"], c["neck_a"]) - drop(c["neck_a"], 22) - i * (MOHM_PER_M[26] / 1000 * .075 + CONTACT), 2) for v in (5.2, 5.0, 4.95, 4.8)}
n = out["cases"]["normal"]; out["computer_volts_normal"] = {v: round(v - base_drop(n["rail_a"], n["neck_a"]) - drop(n["neck_a"], 22) - .94 / i * i * (MOHM_PER_M[26] / 1000 * .075 + CONTACT), 2) for v in (5.2, 5.0, 4.95)}
out["ring_v_at_limit"] = round(5.0 - LOADS[5][3] * F5_OHM, 2)
# guard board: the zener starts to feed the gate, the thyristor fires. Zener 5.6 V +-2 % at 5 mA (BZX79-B5V6), gate 2 mA and 0.6 V typical, 15 mA and 1.5 V at most (BT151)
def trip(vz, slope, ig, vg, r=220): i = ig + vg / r; return round(vz + (i - .005) * slope + vg, 1)
out["guard_trips_at_v"] = dict(typical=trip(5.6, 15, .002, .6), highest=trip(5.71, 20, .015, 1.5))
out["guard_gate_v_at_5v2"] = round(.0005 * 220, 2)                      # zener passes about 0.5 mA at most there (estimated from its curve); it takes 0.25 V to fire even at 125 C
out["guard_heat_w"] = dict(supply_at_its_limit=round(2.25 * 1.5, 1))     # 2.25 A through 1.5 V, only if the supply does not switch off by itself
# how much the fan may draw before 27 W is reached with the regulator at 85 %
out["fan_a_at_27w"] = round((27 - c["mic_w"]) * .85 / 5 - (c["rail_a"] - .22), 2)
# fallback for a board that wants to see 5 V on its USB plug: one resistor from the switched camera 5 V
out["vbus_resistor"] = {f"{k} ohm": dict(most_ma=round(5.2 / k * 1000, 2), most_mw_into_the_board=round(5.2 ** 2 / 4 / k * 1000, 2)) for k in (10000, 1000)}
(HERE / "budget.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
print(json.dumps(out, indent=1))
