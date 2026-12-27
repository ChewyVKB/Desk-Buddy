# Desk Buddy electronics

Nothing is built or tested. Labels: **V** = the maker says so (number = link at the end), **C** = calculated (`budget.py`), **A** = assumed. Nothing is measured yet.

Drawings: `wiring.svg`, `power.svg`, `pinout.svg`, `boards.svg`. All 77 wires: `connections.csv`. Table and drawings use the colours of the wires on the parts list.

## 1. How it is put together

- **Base:** wall supply, HUSB238, fuse F3, heat cut-out K1, Pololu regulator, **guard board**, privacy switch, microphone board with speaker, light ring, arm plug, **base board**.
- **Neck:** ten wires, about 5.1 mm thick together (C).
- **Head:** computer (CM5 on CM5-NANO-B), screen, USB hub, camera, two servos, buzzer, **head board**.

| Hand-soldered part | Value | Job |
|---|---|---|
| F1, F2 (base) | resettable fuses 0.5 A, 1.1 A, **lying flat** | camera wire, arm plug |
| R2, R4, C3 (base) | 10 kΩ, 330 Ω, 100 nF | level shifter |
| C1 (at the ring) | 470 µF | steadies the ring |
| R3, D2, R5, R6 (base) | 330 Ω, 1N4148, 10 kΩ, 22 kΩ | red light, sense wire |
| R1, R7, R8, R9 (head) | 1 kΩ, 330 Ω, 1 kΩ, 330 Ω | servos, ring data, sense, buzzer |
| D1, C2 (head) | 1N5817, 470 µF | camera 5 V one way only; steady 5 V |
| J1, J2, J3 (head) | XH 4-pin, XH 6-pin, EH 3-pin | neck power, neck signals, servos |
| JP1 (head) | open link | joins the arm's data wire one day |
| Q1, D3, R10, C4 (guard) | BT151-500R, BZX79-B5V6, 220 Ω, 100 nF | shorts the 5 V rail if it ever climbs above about 6.3 V |
| F3, F4, F5 (in the wires) | slow fuses 3 A, 4 A, 0.5 A | all 12 V; all 5 V of the head; the light ring |
| K1 (in the 12 V wire) | KSD9700, 75 °C, normally closed | cuts everything when the base gets too hot |

| Colour | Wire |
|---|---|
| grey (22 AWG) | 12 V |
| red, black | 5 V, GND |
| orange (26) | camera 5 V, dead in PRIVATE |
| white (26) | red light, buzzer; thin white (30) is USB D− |
| green, blue, purple (30) | USB D+, ring data, sense |
| yellow (30) | servo and arm data |
| brown | only pin 8 to R1 |

12 V was yellow before. Servo data is yellow now, and both run in the base, so 12 V became grey. The same 22 AWG kit contains it.

## 2. Power for each board

**HUSB238.** It asks for 5 V and 1 A as delivered (V1). Cut 5V, bridge 12V, cut 1A, bridge 2A. The supply gives 2.25 A at 12 V (V2).

**12 V path.** HUSB238 + → F3 → K1 → Pololu VIN. The wire to the privacy switch (B04) starts at the far side of K1, so nothing on 12 V skips the fuse or the cut-out. No solder board carries 12 V.

**Pololu.** Five holes in one row: EN, VIN, GND, GND, VOUT (V14). One wire in each, EN stays empty. The 5 V goes to the guard board first and is shared out from there.

**5 V path.** Pololu → guard board → base board (B08), and → F4 → base board, separate pads (B26, B30). Only the two red neck wires start at those pads. F5 sits in the red wire of the light ring.

**CM5-NANO-B: header pins 2, 4 (5 V) and 6, 9 (GND).** Raspberry Pi accepts 5 V there (V3); Waveshare does not mention it, so T5 checks it.

- **Never plug anything into the board's USB-C while the header feeds it.** Two supplies would push against each other.
- The computer then limits its USB ports to 600 mA (V3). Hub and touch need about 150 mA (A).
- Ready-crimped 26 AWG leads are fine: 0.8 A in each, 16 mV lost in 75 mm, plus up to 32 mV in the contacts (C, 20 mΩ each assumed).
- Pin 7 is cut off and hole 7 filled, so the plug should not go on turned round.

**Screen.** 5 V, 0.44 A (V4) into its *Power* socket. One builder reports that its *Touch* socket also powers the panel (V5), so the touch cable has **no red wire**. T3 checks this.

**Hub.** Four wires from an Adafruit 1827 plug to the USBHOST holes. This is the only USB link with a red wire. The hub's own USB-C socket is the same input: never use both.

**Privacy switch.** Side 1 cuts 12 V to the microphone board, and so to the speaker. Side 2 cuts the camera's 5 V and feeds the red light in PRIVATE. The light proves only side 2.

| Path that could power a switched-off board | Answer |
|---|---|
| 5 V in the USB plugs of microphones and camera | not connected; T7 |
| USB data wires | the computer's side only pulls them down (A); T12 |
| Camera wire touching a red wire | own colour, fuse and end pin; T4 |
| Camera pushing back | D1 blocks it |
| Computer lighting the red light | D2 blocks it |
| Halted computer, sense wire | under 0.4 mA (C) |
| Halted computer, servos | they stay powered: *halted* is not *unplugged* |

## 3. Do the boards notice the computer without USB 5 V?

- **Microphone board: yes, says Seeed.** With 12 V on the terminal, USB 5 V "is not required for enumeration" (V6).
- **Camera: yes, by its program.** Espressif's webcam example starts the USB part in device mode without a sensing pin (V8), and their driver then ties the "5 V present" signals to 1 (V9). Also, the XIAO's 5V pin *is* its USB 5 V wire (V7), and D1 feeds that pin.
- **Therefore the empty 5 V pad of the camera's USB-C plug is live in LIVE.** Cover it.

T4b tries both on the bench before the neck is wired.

**If the microphone board fails T4b,** fit wire X1: 10 kΩ from the switch's side 2 LIVE contact to the 5 V pad of that board's plug. It passes 0.52 mA at most, 0.7 mW (C). In PRIVATE its source is dead too, so it cannot become a hidden supply. If the pad stays under 4.4 V, try 1 kΩ (5.2 mA, 7 mW), nothing smaller. If the camera fails, a resistor cannot help: look at its program and D+/D−.

## 4. Power budget

| 5 V load | Normal | Worst | Basis |
|---|---|---|---|
| Computer at 1.8 GHz | 0.84 A | 1.24 A | V10, V11, scaled (A) |
| Fan | 0.10 A | 0.22 A | A, see below |
| Screen | 0.44 A | 0.44 A | V4 |
| Two servos | 0.15 A | 0.90 A | software limit |
| Ring, 70 lights | 0.15 A | 0.30 A | V13, brightness 0.25 (C) |
| Camera | 0.14 A | 0.35 A | V7 |
| Hub and touch | 0.10 A | 0.15 A | A |
| Red light, chips | 0.01 A | 0.02 A | C |
| **5 V rail (limit 5 A, V14)** | **1.93 A** | **3.62 A** | C |
| Microphone board, 12 V | 0.15 A | 0.30 A | 2 W of sound (A) |
| **Wall supply (limit 27 W)** | **12.5 W, 1.04 A** | **23.7 W, 1.97 A** | C, regulator 90 % |

**Fan.** Waveshare publishes no current for the CM5-FAN-3007-B-5V. Its sister without the B takes 0.2 ± 0.02 A (V15); 0.22 A is used here. The supply limit is reached only at 0.58 A (C).

**Little to spare:** if the regulator is only 85 % efficient, the worst second is 24.9 W, 2.07 A. That is above the 2 A asked for and below the 2.25 A the supply can give. If T11 shows more than 2.0 A at 12 V, lower the ring to 0.20 (saves 0.3 W), then the speaker to 1.5 W (0.6 W).

| Limit | Round version (29.7 W) | New |
|---|---|---|
| Pan, tilt | 450, 700 mA | **300, 600 mA, also stored in the servos** |
| Ring brightness | 0.35 | **0.25** |
| Processor | 1.8 GHz | 1.8 GHz |
| Speaker | none | **about 2 W** |

**Way to the head (2.95 A, C).** Guard board, F4 and base wires lose up to 0.10 V, the 45 cm of neck 0.13 V in 22 AWG (0.24 V in 26 AWG). At worst the computer gets 4.72 V from a 5.0 V regulator, 4.67 V from a 4.95 V one, 4.52 V from a 4.8 V one; normally 0.12 V more. It warns near 4.63 V (V3). **Use a regulator that measures 4.95 V or more.**

**F3 and K1** lose 0.10 V of the 12 V normally, 0.19 V at worst (C). K1 warms itself by 0.05 to 0.19 W.

**Start-up.** The supply gives 5 V, then 12 V. The regulator starts softly (V14), servos limp, ring dark. No surge figure is published.

**Stalled servo.** At its limit: 0.11 N·m (pan), 0.21 N·m (tilt), up to 1.2 W of heat (C, from V12). The software lets go after 0.9 s. If every limit failed and both jammed, the rail would need 6.8 A and the regulator would cut back. The limits stored in the servos keep that at 4.7 A, too little to blow F4 quickly.

**Arm.** No spare watts. It needs a share of the servos' 0.9 A or a 12 V, 3 A supply.

## 5. Protection

| Fault | What is meant to stop it |
|---|---|
| Regulator fails and passes 12 V | **Guard board.** D3 lets current through above about 5.6 V, and near 6.2 V (7.5 V at the very latest) Q1 shorts the 5 V rail (C). The wall supply then switches off or blows F3 |
| Short on 12 V | the supply's own limit, then **F3, 3 A slow** |
| Rubbed or crushed neck wire | **F4, 4 A slow**, for all 5 V in the head. F1 for the camera wire |
| Short in the light ring | **F5, 0.5 A slow** |
| Short in a later arm | F2 |
| Base gets too hot, for any reason | **K1** opens all 12 V at 75 ± 5 °C. It lies under Q1, so it also feels a tripped Q1 |
| Something still burns | flame-retardant plastic (UL 94 V-0) for every printed part but the light ring |

- **None of this has been tested.** The tests below come first; until all have passed, never leave the robot running alone.
- **K1 closes again by itself** when it has cooled. If the robot dies hot and comes back later, unplug it and look for the cause.
- **A blown F3, F4 or F5 has a cause too.** Find it before fitting a new one. Buy two of each. Never fit a bigger one.
- **After the guard board has tripped,** unplug for a minute. If 5 V is still too high at T2, the regulator is dead.
- **Limits of this protection:** a weak short that draws less than a fuse needs, and a bad joint that gets hot, are caught only by K1, and only in the base. The head has no cut-out of its own; the computer slows itself down when hot.
- **K1 opens at 70 °C at the earliest.** After a long full load the base may reach about 65 °C at K1 (C, with 25 °C in the room), so a hot room could trip it.
- **F1 and F2 lie flat** (about 14 × 9 × 3 mm each); F2 is 14.0 mm high standing.
- **Reversed wires:** the microphone board's terminal and the light strip have no key. Check polarity every time.
- **Neck wires:** the openings have round edges; sand them smooth. Tie the bundle above and below the neck. Look at it after the first week.
- **Regulator:** up to 2.1 W of heat (C); two M2 posts, air around it.
- **Buzzer:** accept the Adafruit 160. Now it is played at 880 to 1480 Hz; it is loudest near 4 kHz (V16). Changing the tones costs nothing. Shops list 60 or 70 dB at 10 cm, so 46 to 56 dB at half a metre (C). Still too quiet: move its GND leg to pin 16 through 330 Ω and drive both pins in opposition, "double the volume" (V16).

**Tests, in this order. Unplug before each new part.**

| Test | Connected | Must show |
|---|---|---|
| T0 | nothing powered | no beep between 12 V, 5 V, GND or neighbouring pins. F3, F4, F5 and K1 each beep from end to end |
| **T0a** | K1 alone, meter on beep, hair dryer on hot | the beep stops within a few minutes and comes back when K1 has cooled |
| **T0b** | guard board alone: 9 V battery, + through 100 Ω to 5 V, − to GND, for two seconds (the resistor gets warm) | the meter across the guard board jumps to about 1 V: it has tripped. If it shows more than 7.5 V, do not go on |
| T1 | HUSB238 | 11.4 to 12.6 V, right way round |
| T2 | + F3, K1, Pololu, guard board | 4.95 to 5.2 V at the guard board, and it stays there. Q1's pin G: under 0.3 V |
| T3 | + screen's Power plug | 5 V on the Touch socket: no red wire. 0 V: add it |
| T4 | + switch, base board | LIVE: 12 V, N7 5 V, N9 0 V. PRIVATE: 0, 0, about 3.1 V |
| **T4b** | + microphone board, camera, hub (short temporary wires; hub GND joined to the base board's GND; hub on any computer through its USB-C socket) | both appear in ten out of ten switchings to LIVE, and vanish in PRIVATE |
| T5 | CM5-NANO-B with CM5, alone, on its USB-C | 5 V on pins 2 and 4, 3.3 V on 1 and 17 |
| T6 | neck wires | each beeps only to its own end |
| T7 | USB plugs | no beep from the hub's port 5 V pads to any wire |
| T8 | + computer by header, hub by USBHOST | `vcgencmd get_throttled` says `0x0`; note the fan's current |
| T9 | + ring at 0.05 | rail on the base board above 4.85 V |
| T10 | + servos, one at a time | IDs 2 and 1 answer |
| T11 | everything busy | 2.0 A or less at 12 V, 4.65 V or more at the computer |
| T12 | PRIVATE, running, then halted | 0 V at both boards' supply and USB 5 V pads |
| **T13** | the heat test in the build guide: closed robot, one hour of T11 in a room of 25 °C, one probe underneath at the regulator's screws, one on top of the base above them, someone beside it | both below 60 °C, and the robot does not switch itself off |

## 6. Screen on Raspberry Pi OS

The maker's `hdmi_timings` line is ignored by today's graphics driver (V17). One builder found that the panel gives no usable description of itself (V5). Plan:

1. `make_edid.py` makes that description from the maker's timing: 1440×2560, 50 Hz, 206 MHz.
2. It goes into the start-up image; `cmdline.txt` names it (V18). Exact lines: `software-changes.md`.
3. The desktop turns the picture (`transform 90` or `270`) at `scale 2`: 1280×720 units.
4. Touch follows the screen setting; only if not, use the maker's matrix (V4).

**Needs the real screen:** picture at all, port name, direction, touch, smoothness at 50 Hz, and the ribbon parts, whose maker states no resolution limit.

**Night:** dim the picture (always works, backlight still glows), then `wlr-randr --off` (test the backlight and waking by touch). Others: DDC/CI (not mentioned by the maker), the PWM pad (solder job; use GPIO12), the ON/OFF button.

## 7. Soldering the three boards

Every hole: `boards.svg`, `boards.csv`. `check_boards.py` compares them with `connections.csv`. The board (Adafruit 4785) joins no holes, so every bridge is yours to make.

1. **Cut each board from the middle of its own 40 × 60 mm piece**, so the corner holes fall away. Base: 11 rows, saw 2.3 mm outside the outer rows. Head: 10 rows, saw 0.9 mm above row 1, 1.3 mm below row 10, 1 mm outside columns a and n. Guard: 5 columns by 6 rows, 13.6 × 17 mm, from the third piece.
2. Drill the 2.7 mm holes where drawn: two in base and head board, one in the guard board (at c1). Write a1 on both sides.
3. Solder from low to high: resistors and diodes, U1, C3, C4, sockets, C2, F1 and F2. Then the wires. Clip the ends short. Q1 comes last: straight legs, only the tips bent down into e3, e4, e5.
4. Thin bridges: solder, or a clipped resistor leg.
5. **Thick rails last, over the wire ends: bare tinned 22 AWG wire, soldered at every hole.** They carry up to 3.6 A (C). Base: S1, S2, S3 (5 V), S4 (GND). Head: T1, T2, T3 (5 V), T4, T5, T6 (GND). Guard: U1, U2 (GND), U4, U5 (5 V). Solder alone is not enough there.
6. Leave k4 and k5 on the head board apart (JP1).
7. **F3, F4, F5 and K1 go into their wires:** wrap the leads once round the wire end, solder, then heat-shrink over the joint and the whole fuse. Hold K1's lead with pliers while soldering, so the heat stays out of it.
8. **Q1's metal side is joined to 5 V.** It lies on K1's plastic case; no bare wire may touch it.
9. Do test T0 on each board before it gets power, and T0b on the guard board.

Height above the board: base 6 mm at most, head 9.8 mm at the plugs and about 11.5 mm at C2 (A). Keep wires off the fuses: a tripped one gets hot (A).

## Sources

V1 learn.adafruit.com/adafruit-husb238-usb-type-c-power-delivery-breakout/pinouts · V2 raspberrypi.com/products/27w-power-supply · V3 raspberrypi.com/documentation/computers/raspberry-pi.html · V4 waveshare.com/wiki/5.5inch_1440x2560_LCD · V5 github.com/RonishNadar/pi5-cyberdeck (private builder) · V6 wiki.seeedstudio.com/respeaker_flex_introduction · V7 wiki.seeedstudio.com/xiao_esp32s3_getting_started · V8 github.com/espressif/esp-iot-solution, usb_device_uvc.c · V9 github.com/espressif/esp-idf, v5.1, usb_phy.c · V10 CM5 data sheet RP-008180-DS (search results) · V11 tomshardware.com, CM5 review · V12 emanual.robotis.com/docs/en/dxl/x/xl330-m288 · V13 waveshare.com/rgb-27-5v-160d.htm · V14 pololu.com/product/2851 · V15 waveshare.com/product/accessories/cm5-fan-3007-5v.htm · V16 adafruit.com/product/160 · V17 white paper RP-004341-WP · V18 docs.kernel.org/admin-guide/edid.html
