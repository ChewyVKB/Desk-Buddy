# Desk Buddy, production unit: the one sheet of locked facts (27 December 2026)

Everything (3D model, drawings, parts list, guide, spec) must agree with this sheet. If the 3D model has to differ, `model.json`
(written by the CAD job, next to this file) wins, and this sheet gets corrected. All sizes in mm.
Labels: V = maker's page or drawing, P = measured from the maker's photo (about 0.7 mm either way), D = our own decision,
G = guess, to be measured on the real part.

## 1 What it is
A desk companion robot. White rounded box-shaped head (16:9 touch screen as the face, black glass front to the edge with a
hairline of white, camera hidden behind the black glass above the picture) on a round white base with a thin light ring.
Pan +-150 deg, tilt -15 (down) to +35 (up). Hardware privacy switch on the base. On 24/7. Nothing is built or tested yet.

## 2 Outside (D, approved by the owner; do not change the look)
- Whole robot 143.2 wide x 121.4 high; base 150 across x 20 high. Tilt axis 76.2 above the desk, 12 in front of the pan axis.
- Head 143.2 x 90.3 x 84 deep, front corners R12.4; tilt axis at the head's centre height, 24.5 behind the front face.
- Outline of the head: see `S/blk/fit_touch.py`, function size(y) (the same shape the approved pictures use).
- Front: one black area 140.4 x 87.5, corners R11, only about 1.4 of white around it, the white edge rolls back (1.2 x 1.6).
- White/off-white PETG body (#e9e6df). No visible screws, dots or seams on the front, top and sides.
- No weird shapes, everything rounded, friendly.

## 3 Screen: Waveshare "5.5inch 1440x2560 LCD", SKU 23112, the display-only version ($64.99 to $70.99) (V)
- Glass 140.40 x 74.76, corners R4. Clear window 121.76 x 68.70. Depth 8.70 to the tips of the posts; the back of its circuit
  board is 4.70 behind the glass front, the posts are 4.00 tall.
- 1440 x 2560 IPS, 260 cd/m2, 10-point touch, 5 V 0.44 A. Used in landscape by software.
- Inputs: full-size HDMI, micro-USB "Power", micro-USB "Touch", 3.5 mm jack, 4-pin sound header (last two unused).
  Two small buttons on the back: ON/OFF (backlight) and Touch Rotate. Screws come in the box ("screws pack"), size not stated:
  probably M2.5 like a Raspberry Pi (G).
- Seen FROM THE BACK with the HDMI port at the top, measured from the glass centre, x right, z up (P, scaled so that the inner four
  posts match the 58 x 49 Raspberry Pi pattern):
  posts: (-48.6, 31.8) (-18.1, 23.8) (40.0, 23.8) (61.9, 17.1) (-59.7, -30.8) (-18.1, -25.1) (40.0, -25.1) (61.9, -30.1)
  HDMI mouth centre x 12.6, z 29.8, opening up (7.6 inside the glass edge); Power mouth x 32.8, z 28.4, opening up;
  Touch mouth x -46.3, z -18.8, opening to -x, with a cut-out in the board for the plug; jack x -9.7, z 29.8;
  sound header x -32.7, z -34; buttons x -44.5, z -3.0 and -8.9.
- Slots or oversize holes with washers wherever the frame meets the posts, so 1 mm of error does no harm.

## 4 Front covering (D)
- Two flush black strips (one printed part, black PETG, printed face down on a smooth plate) fill the front above and below the glass,
  6.37 each. The camera looks through a small hole in the upper strip.
- One clear glossy screen-protector film (PET, 0.2 or thinner, cut to 140.4 x 87.5, R11) covers glass and strips, so it reads as one
  sheet of glass. Touch works through it. It is replaceable.

## 5 Computer
- Raspberry Pi Compute Module 5 Lite, 4 GB, wireless (CM5104000), Raspberry Pi cooler for CM5 (56 x 41 x 12.7, has a fan).
- Waveshare CM5-NANO-B ($17.99): 56 x 41, corners R3 (V drawing). One mini HDMI, one USB-A 3.2, USB-C (5 V in / programming),
  RJ45 (13.5 high), 3.5 mm jack, 2 x 22-pin MIPI, 40 header holes (come unsoldered), microSD for the Lite module, 4-pin fan plug,
  RTC battery plug, buttons BOOT, PSW, KEY (GPIO21).
- Places on the board, component side up, origin bottom-left, X along the 56 side (P, 0.3 mm): mini HDMI X 1.5..13.4, Y 33.5..41.5,
  mouth to +Y; USB-A X 40.6..54.7, Y 27..43.3, 7.2 high, mouth to +Y; USB-C X 2.9..11.9, mouth to -Y; RJ45 X 38.5..56, Y -2.3..12.5;
  jack Y 11..18 at the X=0 edge; MIPI X 20..36.5, Y 27..40, 6 high; fan plug X 31..37.5, Y 0..6; header row Y 20..24 roughly.
  Hole positions not published: the module's own four M2.5 holes (48 x 33, V Raspberry Pi) carry the stack.
- Whole stack (cooler, module, board, RJ45) taken as 31 to 33 thick (G).
- Place (packing search, 0 overlap, 95 to 307 free positions): standing on the head's LEFT side seen from the front (-X), long side
  vertical, HDMI and USB-A plugs pointing to the back, connectors toward the neck, cooler toward the side wall. Bounding box with
  plugs about x -49..-17, y -14..47, z -27..33 in the head frame. The right side (+X) stays free for the USB hub and the arm plug.
## 6 Cables inside the head
- Picture: mini HDMI (board) to full HDMI (screen), flat ribbon type, about 20 cm, 2560x1440 at 50 to 60 Hz (needs a 4K30 grade cable).
- Touch: micro-USB to the USB hub. Screen power: 5 V rail to the screen's Power micro-USB.
- Hub (Adafruit CH334F, 4 ports): touch, microphones, camera; the 4th port is the spare for the future arm.
## 7 Kept from the earlier version
2 x ROBOTIS XL330-M288-T; Seeed reSpeaker Flex XVF3800 circular 4-mic; Same Sky CES-40277-44-L200 speaker; OV5640 on Seeed XIAO
ESP32-S3 Sense as USB webcam (8.5 x 8.5 camera head, lens centre 39.9 above the head's centre); Adafruit HUSB238; Pololu D24V50F5;
WS2812B strip 2.7 wide 160/m; MTS-202 switch; SN74AHCT125N; Raspberry Pi 27 W supply; 623ZZ bearing; PTFE tape turntable; nine wires
through the neck; USB pairs for microphones and camera carry no 5 V so the switch really cuts them; one-resistor servo line on
GPIO14/15; sense line GPIO17; buzzer GPIO18; ring data GPIO10 (SPI).
## 8 New in this version
- Base really 150 across (was 128). Room for more steel, so it is much harder to tip: aim for 4 N or more at the very top.
- Light ring gets longer: about 70 lights (was 56); total current stays capped by the software.
- Arm-ready: the base carries threaded inserts for a future helping-hand plate and a covered opening with a spare servo plug
  (5 V, GND, servo data). The arm itself is not designed yet.
## 9 Files and who owns them (nobody else writes there)
- CAD job: the 3D Builds artifact, `S/prod/cad*`, `Desk Buddy/enclosure/`, and `S/prod/model.json`.
- Parts job: `S/prod/research/`, later `docs/parts-list.xlsx`.
- Electronics job: `S/prod/electronics/`, later the wiring drawings.
- Drawings job: `S/prod/drawings/`, `docs/blueprints.pdf`. Guide job: `docs/BUILD-GUIDE.*`, `docs/pictures/`. Spec job: `docs/SPEC.md`, data sheet.
`S` = the folder `making/` ; `Desk Buddy` = the project folder
The round version is kept in `Desk Buddy/older/round version/`. Never edit it.

## 10 Wiring decisions (from the electronics job, `S/prod/electronics/`; these win over sections 6 to 8)
- TEN neck wires: 5 V x2 and GND x2 in 22 AWG, camera 5 V in 26 AWG, USB D+/D-, ring data, sense, arm data in 30 AWG. Bundle 5.1 thick.
- Computer is fed through header pins 2/4 (5 V) and 6/9 (GND); its USB-C stays empty. Screen is fed only through its Power socket; the
  touch, microphone and camera USB cables have no red wire.
- Two small hand-soldered boards: base board (about 40 x 30) and head board (about 35 x 25). Resettable fuses 0.5 A (camera) and 1.1 A (arm).
- HUSB238 set to 12 V AND 2 A. Regulator on two M2 posts, not tape. Passive piezo buzzer. Sense divider 10 k / 22 k with a 1N4148.
- Limits: pan 400 mA, tilt 600 mA (also stored in the servos), ring brightness 0.25, 1.8 GHz, speaker about 2 W.
- Power, calculated: normal 12.3 W, worst case 23.4 W (24.5 W at 85 % regulator efficiency) of 27 W; 5 V rail 3.56 A of 5 A.
- Arm plug (3-pin servo plug: GND, 5 V, data) sits in the BASE only. Today's supply has no spare power for an arm.
- Screen runs at 50 Hz (maker's published timing); needs a home-made screen description file (EDID), only checked by its own script.
- Face works in 1280 x 720 units (1440 x 2560 turned, scale 2).
- Regulator dropout, touch socket feeding the panel, header power on the NANO-B: bench tests T0 to T12 settle them.

## 11 Parts settled by the search (`S/prod/research/`; win over section 5 to 7)
- Cooler: Waveshare CM5-FAN-3007-B-5V, 55 x 40 x 13.0, WITH fan (the Raspberry Pi CM5 cooler has none). Shell needs air slots.
- Picture cable: Waveshare DIY set: HDMI Adapter Vertical SKU 14527 (screen), MINI HDMI Adapter Vertical SKU 22623 (computer), 20-pin ribbon
  SKU 14721 (0.2 m). NOT "Vertical (B)". Fallback ADT-Link HAC-MM-20P. Test at full resolution on the bench first.
- Plugs: Adafruit 1826 micro-USB (screen Touch and Power), Adafruit 1827 USB-A (computer to hub). Hub has solder pads.
- M3 inserts 4.6 across, 5.7 long, 4.0 hole. No M2 x 3 wide-head screws. Buzzer Adafruit 160 (passive piezo).

## 12 Power and wiring, final (wins over section 10)
- Pan limit is 300 mA (not 400), tilt 600 mA. Normal 12.5 W; worst second 23.7 W = 1.97 A at 12 V (24.9 W = 2.07 A if the regulator is 85 % efficient);
  5 V rail 3.62 A of 5 A; neck 2.95 A. Supply 27 W (2.25 A at 12 V). Fan current assumed 0.22 A.
- Wire colours: 12 V GREY, 5 V red, GND black, camera 5 V orange, red light and buzzer white, USB D- thin white, USB D+ green, ring data blue,
  sense purple, servo and arm data yellow, brown only pin 8 to R1. 71 wires in connections.csv. Both fuses lie flat. C1 (470 uF) sits at the ring.
- New bench test T4b (do microphone board and camera appear without USB 5 V). Microphone board: Seeed says yes. Fallback wire X1, 10 k, dead in PRIVATE.
- The red light only proves that the camera side switched. Say so in the guide.

## Changed on 27 December 2026: protection

These win over anything older above.

- Plastic: flame-retardant PC (UL 94 V-0), white and black; PETG V-0 for an open printer; the light ring stays clear PETG.
- Three solder boards: base, head, and a guard board (13.6 x 17) with a BT151 thyristor and a BZX79-B5V6 that shorts the 5 V rail near 6.2 V.
- Slow fuses in the wires: F3 3 A (12 V), F4 4 A (5 V to the head), F5 0.5 A (light ring). F1 and F2 stay on the base board.
- Heat cut-out KSD9700, 75 C, normally closed, in the 12 V wire behind F3, under the thyristor.
- 77 wires, ten through the neck. 20 steel weights in seven pockets. Wire openings with round edges.
