# Questions, conflicts and risks

## New since the parts search

- **12 V wires are grey now, not yellow.** The 30 AWG kit has no grey, so servo and arm data became yellow. Yellow 12 V would then run next to a yellow data wire in the base. Grey is in the 22 AWG kit that is already on the list, so nothing extra to buy. The guide and any other drawing must follow.
- **Power figures:** normal 12.5 W, worst 23.7 W (24.9 W at 85 %), 5 V rail 3.62 A, neck 2.95 A.
- **Test T4b is new,** between T4 and T5: do both boards appear on a computer without 5 V on their USB plugs?
- **Header plug: 26 AWG confirmed.** 0.8 A in each lead, 16 mV lost over 75 mm (19 mV over 90 mm), plus up to 32 mV in the contacts if they have 20 mΩ each (assumed; Pololu gives no current rating).
- **Fuses F1 and F2: both lie flat.** Each needs about 14 × 9 × 3 mm of board. The 40 × 30 mm half has only 14 × 10 holes and gets tight, even with the 470 µF capacitor moved to the ring. 40 × 40 mm would be easier.
- **Buzzer: accepted,** with higher tones (see software-changes.md) and a two-pin fallback.

## Conflicts with FACTS.md

| FACTS.md says | This design needs | Why |
|---|---|---|
| nine wires through the neck | **ten** | the arm plug is in the base, the servo line in the head. Without an arm plug it is nine |
| (old guide) 26 AWG for neck power | **22 AWG** for the four power wires | 26 AWG leaves the computer close to its low-voltage warning at the worst moment. The bundle grows from about 4.3 to 5.1 mm, so the neck slot should be 6 mm or more, and it is stiffer to turn |
| the hub's fourth port is for the future arm | a USB arm would need **two more neck wires** | the hub is in the head, the arm on the base. The servo plug is the better way in |
| arm plug on the head's right side (section 5) and in the base (section 8) | the design puts it in the **base** | the task and section 8 say base. Please settle it |
| picture at 50 to 60 Hz | **50 Hz** | the maker publishes only 50 Hz timing |
| about 70 lights | an **even** number, 70 = 437.5 mm of strip | the strip can be cut every 12.5 mm |

## For the CAD job

- Room for the base board (about 40 × 30 × 12 mm) and the head board (about 35 × 25 × 12 mm). Sizes assumed.
- Room behind the CM5-NANO-B for a 2 × 10 header plug, and for the plugs of the hub, camera and microphone cables.
- The regulator needs two M2 posts and air. Foam tape is not good enough for up to 2 W.
- The camera's USB-C plug has a live 5 V pad in LIVE. Leave room to cover it.
- 45 cm of neck wire is taken from the round version. It should be measured in the new model.

## For the parts list

Everything this design needs is on it, including the 10 kΩ or 1 kΩ for the fallback wire X1 and the 330 Ω for a two-pin buzzer (resistor kit). The wire notes there should say 12 V = grey. The speaker has bare ends: solder them to the pads beside the board's speaker socket.

## For the guide

- The HUSB238 has a second link to change, for **current** (1 A to 2 A). The old guide only mentions the voltage link.
- The sense divider changes from 1.8 k and 3.3 k to 10 k and 22 k with a diode. With the old one the computer could faintly drive the red light.

## Not known until the parts are here

| Doubt | How to settle it |
|---|---|
| Do header pins 2 and 4 connect to the 5 V input of the CM5-NANO-B? Waveshare does not say. Its circuit drawing is a PDF that was not opened, because downloads were not allowed | T5, or read https://files.waveshare.com/wiki/CM5-NANO-B/CM5-NANO-B-Sch.pdf |
| Does the screen's Touch socket carry 5 V? One private builder says so | T3 |
| Does the home-made screen description work? It only passed its own check | the real screen; until then use an ordinary HDMI monitor |
| Do the boards appear on USB without the 5 V wire? Microphone board: Seeed says yes when 12 V feeds it. Camera: Espressif's source code says yes. Nobody has tried this exact build. XMOS's own page did not answer; a search result says the pin that would sense 5 V is unused | T4b. Fallback for the microphone board: wire X1, at most 0.52 mA, dead in PRIVATE |
| How much does the fan draw? Not published; 0.22 A taken from its sister | T8. The supply limit is reached at 0.58 A |
| Are the ten ribbon leads in the usual rainbow colours? Pololu's text does not list them | look; `pinout.svg` needs two red, two black, one each of brown, yellow, purple, blue, white |
| Does the backlight go dark with the picture off, and does touch still work? | the real screen |
| One-resistor servo line: common among hobbyists, not confirmed by ROBOTIS | T10. Fallback: ROBOTIS U2D2 on the hub |
| Fast USB (480 Mbit/s) over 45 cm of thin twisted wire | long camera and sound test while the head moves. Fallback: thin shielded USB cable |
| Is 600 mA enough to tilt the new head? About 0.21 N·m (calculated) | balance the head first, then T10 |
| MTS-202 switch: no published direct-current rating | it switches 0.30 A at 12 V and 0.35 A at 5 V, far below its 3 A at 250 V AC |
| The worst second needs 1.97 A at 12 V (2.07 A at 85 % efficiency); 2 A is asked for, 2.25 A is what the supply can give | T11. If above 2.0 A: ring to 0.20, then speaker to 1.5 W |
| Microphone board: no published current. 1.2 W assumed | meter in the 12 V wire |

## Risks to accept or change

- **PRIVATE and the red light:** the light shows that the camera side switched. It does not show that the microphone side did.
- **Regulator failure:** the guard board is meant to short the 5 V rail before 7.5 V. The screen, computer and servos are rated for about 5.5 to 6 V, so a slow climb to 6 V would not trip it and could still harm them.
- **Cut-out K1:** its plastic case (20 × 8 × 4.2 mm) and its 75 ± 5 °C come from shop pages, not from a maker's data sheet. Test T0a checks that it opens.
- **Arm:** today's supply has no power left for one.
