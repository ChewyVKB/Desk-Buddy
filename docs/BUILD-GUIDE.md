# Desk Buddy

![Desk Buddy](pictures/hero.jpg)

A desk robot that looks at whoever is talking and helps with studying, languages and everyday tasks. The whole front is a 5.5 inch touch screen. The robot is 150 mm wide and 122 mm tall, and its body comes from a home 3D printer.

**Nobody has built this robot yet.** The body is a finished 3D model, the wiring is worked out wire by wire, and the software runs on a PC. Purple boxes mark open guesses. `Start Desk Buddy.cmd` shows on a PC how the robot behaves, before any part is bought. The early steps settle the biggest guesses while everything is still loose on the bench, so the order matters.

| Requirements | |
|---|---|
| Time | two or three printing days, three evenings of building, one evening of setup |
| Printer | a bed of 180 × 180 mm or larger, able to print **flame-retardant** plastic: PC in a closed printer (nozzle 270 °C, bed 100 °C), or PETG V-0 in an open one |
| For printing | something that dries the PC plastic at 80 °C for 8 hours (a filament dryer that reaches it, or the printer's own drying mode), and a glue stick for the plate |
| Tools | soldering iron with a fine tip, multimeter, small Phillips and hex drivers, side cutters, tweezers, calipers, crimp pliers for small plugs |
| Skills | some soldering experience |
| Shopping | `parts-list.xlsx`, about $830 plus shipping. Order the computer module first |

**The other papers.** `blueprints.pdf` has every size. `wiring.pdf` has the three wiring drawings, the three solder boards and all 77 wires. `DATA-SHEET.pdf` is the short version of everything.

> **Four rules.**
> Unplug before touching a wire. Measure a voltage before connecting it. Never plug a servo in or out while it has power. Lift the robot by its base, never by its head.

> **Safety.** This is a hobby design that no engineer has checked. It uses 12 V and up to 27 W, and it stays on all day. Someone who knows electronics should look at the wiring before the first long run. Keep the robot away from small children: it has tiny parts, and the head can pinch a finger lightly. Keep drinks away from its slots.

> **Do not leave it running alone or overnight until every test in this guide has passed.** It has three layers against a fault: fuses and a guard against too much voltage, a heat cut-out, and flame-retardant plastic. They are worked out on paper, and nobody has tried them yet. The tests that matter most are T0a, T0b, T2 and the heat test. Do not leave any of these parts out, and do not print the body in ordinary plastic.

![All the parts](pictures/exploded.jpg)

## 1. Measure before you print

A few sizes in the model come from photos, because the makers do not publish them. Checking them when the parts arrive takes ten minutes and can save two days of printing.

| Measure | The model expects | If it differs |
|---|---|---|
| The screen's eight posts | the pattern on the 1:1 page of `blueprints.pdf`. Lay the screen on it | up to 1 mm off is fine, the holes are oversize |
| Thread of those posts | M2.5 | use the screws from the screen's box |
| Computer, module and cooler stacked | 31 to 33 mm thick | the two clips have slots; more than 34 mm needs a change |
| One steel weight | 19 × 12 × 3 mm, without its glue pad | must fit the pockets in the floor, so measure it **before you print the floor** |
| Clear front film | 0.25 mm or thinner | the edge of a thicker film is easier to feel and to peel off |
| The two holes of the 5 V regulator | 13.5 × 16.0 mm apart | drill new ones in the floor |
| Heat cut-out | 20 × 8 × 4.2 mm, plastic case | its pocket in the floor is 9.4 mm wide |
| The front of a servo | a free screw hole at each corner | leave out that one screw |

To change the model, open `enclosure/desk_buddy.step` in any CAD program.

## 2. Print the parts

**Flame-retardant plastic, rated UL 94 V-0,** for everything but the clear light ring. Ordinary PETG, PLA and ABS burn, so do not use them. 0.4 mm nozzle, 0.2 mm layers. The choice depends on the printer:

| Printer | Plastic | Settings |
|---|---|---|
| closed, nozzle to 270 °C, bed to 100 °C | **PC FR** (parts list), white and black | dry the spool 8 hours at 80 °C; nozzle 260 to 280 °C, bed 90 to 110 °C, door shut; glue stick on the plate |
| open | **PETG V-0**, natural and black | the maker's settings. The white parts turn out milky |

The clear light ring is ordinary clear PETG, 3 g.

| File | Part | Colour | Side on the bed | Supports | Infill | Weight |
|---|---|---|---|---|---|---|
| `shell.stl` | Head shell | white | front (open side) | yes, inside | 25 % | 73 g |
| `body.stl` | Base body | white | bottom (open side) | yes, the whole underside of the deck | 25 % | 53 g |
| `floor.stl` | Floor | black | bottom | no | 60 % | 48 g |
| `frame.stl` | Head frame | black | front (flat side) | a little | 100 % | 65 g |
| `neck.stl` | Neck | black | bottom (turntable) | a little | 100 % | 27 g |
| `yoke.stl` | Tilt yoke | black | front | no, brim | 100 % | 16 g |
| `face.stl` | Face plate | black | front, on a smooth plate | yes, under the two side rails | 60 % | 19 g |
| `cover.stl` | Slot cover | black | right side | a little, brim | 100 % | 2.5 g |
| `glow.stl` | Glow ring | clear | bottom | no | 100 % | 3.4 g |
| `skin.stl` | Deck skin | black | bottom | no | 100 % | 1.3 g |
| `lid.stl` | Plug lid | black | bottom (outside) | no | 100 % | <1 g |
| `clip.stl` | Computer clip × 2 | black | flat side | no | 100 % | <1 g |
| `cap.stl` | Switch cap | white | inner end | no, brim | 100 % | <1 g |

Walls: four, but five for head frame, neck and tilt yoke; three for glow ring, plug lid and switch cap; two for deck skin.

The files are in `enclosure/print`, already turned the right way up. Together they weigh about 310 g, plus supports.

* **Neck, frame and yoke carry the load.** Print them solid, a little hotter and slower than usual, with the fan low. If a test strip breaks between its layers by hand, the printer is too cold.
* **The black front** goes face down on a smooth, shiny plate, so it looks like glass.
* **The white shell** can be sanded with 240 and 400 grit. Leave it unpainted: paint is not flame-retardant.

**Threads.** Press the ten brass M3 inserts in with the iron at about 230 °C (PC: about 280 °C): four in the base body, four in the floor, two in the back of the head frame. Go slowly and stop when they are level.

## 3. The computer and the screen, on the bench

This settles the riskiest guess: whether this screen shows a sharp picture through the thin flat cable.

1. Press the module onto the carrier board, then the cooler onto the module, and plug in its fan. Cut the loose pin strip to 2 × 10 pins and solder it to **pins 1 to 20**, pins on the side away from the module.
2. On a PC, open **Raspberry Pi Imager**. Choose *Raspberry Pi 5*, then *Raspberry Pi OS (64-bit)*, the normal one with desktop. In the settings, enter a name, a user and the Wi-Fi, and turn on *Enable SSH*. Write the card and put it in the board.
3. Join the board to an ordinary monitor or TV with a mini HDMI cable. Power the board through its own USB-C socket with the 27 W supply. The first start takes a minute or two.
4. **Test T5.** With the meter on the pin strip: **5 V on pins 2 and 4**, 3.3 V on pins 1 and 17. Later the robot feeds the computer through these pins, so they must be joined to 5 V. If they are not, stop here.
5. Copy the `software` folder to it, log in over SSH, and run:

```
cd software
bash deploy/install.sh
sudo reboot
```

6. Switch off. Join the real screen with the two plug boards and the flat ribbon, and power the screen from any USB charger with the cable from its box. Switch on.

> **If there is no picture:** this screen does not tell the computer what it can show, so the installer adds a description. That description has only been checked on paper. Look at `dmesg | grep -i edid` and `ls /sys/class/drm` (the port may be called `HDMI-A-2`). If an ordinary HDMI cable works and the ribbon does not, use the ADT-Link cable named in the parts list.

**Test:** the picture is sharp and steady for ten minutes, the right way up, and a touch lands where the finger is.

## 4. The three small boards

![The three solder boards](pictures/boards.png)

Three pieces of 4 × 6 cm perfboard, one for each: saw 40 × 30 mm for the base, 35 × 25 mm for the head and 13.6 × 17 mm for the guard board, always out of the middle. The drawing shows every hole, from both sides; `wiring.pdf` has it larger, and `wiring/boards.csv` lists it hole by hole. The board itself joins nothing, so every line in the drawing has to be made by hand.

1. Drill the 2.7 mm mounting holes first: two in the base and head board, one in the guard board. Write *a1* in the same corner on both sides.
2. Solder the flat parts, then the taller ones. **Fuses F1 and F2 lie flat.** Mind the stripes of the diodes and the capacitor, and the notch of the chip. On the head board, holes **k4 and k5 must not touch**.
3. **The guard board** gets the thyristor Q1 last: legs straight, only the tips bent down into e3, e4 and e5, metal side down.
4. Hold each board against the light and compare it with the drawing. The wires come later, step by step; each has its own hole.
5. **The thick lines come last,** when a rail has all its wires: bare 22 AWG wire along the rail, soldered at every hole. They carry up to 3.6 A.

**Test T0.** Before each board gets power for the first time, meter on *continuity*: no beep between 5 V and GND, and no beep between neighbouring pins.

**Test T0b, the guard board alone.** It should short the 5 V rail if the voltage ever climbs too high. Join the plus of a 9 V battery through a **100 Ω** resistor to its 5 V, minus to GND, meter across the board on volts. Hold it for two seconds, because the resistor gets warm. The meter must drop to **about 1 V**. If it shows more than 7.5 V, the guard board is not working: check the stripe of D3 and the legs of Q1.

## 5. Power, on the bench

Every later step trusts these two voltages. **From the supply on, the order is: HUSB238, fuse F3, heat cut-out K1, regulator, guard board.** Never leave one out, not even for a quick try.

1. On the **HUSB238** board, change four small solder links: **cut 5V, bridge 12V, cut 1A, bridge 2A**.
2. **Test T1.** Plug in the supply: **11.4 to 12.6 V** at the terminals, plus where it says plus. If it says 5 V, the 12 V link is not closed. Unplug.
3. **Test T0a, the heat cut-out alone.** Meter on *continuity* across its two wires: it beeps. Blow hot air on it with a hair dryer: within a few minutes the beep must stop, and it must come back when the part has cooled. Throw away one that does not.
4. **The 12 V wire.** Grey wire from HUSB238 plus to **fuse F3 (3 A)**, from there to one wire of the cut-out. The cut-out's other wire goes to **VIN** of the regulator. Into that same joint solder the grey wire for the privacy switch, 17 cm, and cover its free end. Hold the cut-out's wires with pliers while soldering, so the heat stays out of it. Heat-shrink over every joint and over the whole fuse.
5. **The Pololu regulator** has five holes in a row: EN, VIN, GND, GND, VOUT. **One wire in each, EN stays empty.** The first GND goes to the HUSB238's minus, the second GND (B09) and VOUT (B07) go to the guard board.
6. **Test T2.** Plug in. On the guard board: **4.95 to 5.2 V**, and it stays there. With less, the computer complains when everything runs at once: ask for another regulator. Close to 0 V means the guard has tripped or a joint is shorted: unplug and look.
7. **Test T3.** Power only the screen, through its *Power* socket. Measure the 5 V contact of its *Touch* socket. If 5 V is there, the touch cable gets **no red wire**. If not, it needs one.

## 6. The camera program

The small camera computer becomes an ordinary USB webcam, with Espressif's own example.

1. Swap the camera that came on the XIAO for the **OV5640** with the heat sink: lift the black latch, slide the old cable out and the new one in, close the latch.
2. On a PC, install Espressif's **ESP-IDF** and get the example `usb_webcam` from their `esp-iot-solution` repository (folder `examples/usb/device/usb_webcam`).
3. In that folder:

```
idf.py set-target esp32s3
idf.py menuconfig
```

4. In the menu open *USB WebCam config → Camera Pin Configuration → Select Camera Pinout → Custom Camera Pinout*, and type these numbers:

| Signal | Pin | Signal | Pin | Signal | Pin | Signal | Pin |
|---|---|---|---|---|---|---|---|
| XCLK | 10 | SDA | 40 | SCL | 39 | PCLK | 13 |
| Y2 | 15 | Y3 | 17 | Y4 | 18 | Y5 | 16 |
| Y6 | 14 | Y7 | 12 | Y8 | 11 | Y9 | 48 |
| VSYNC | 38 | HREF | 47 | PWDN | −1 | RESET | −1 |

5. Choose *isochronous* transfer. Leave every option about *self powered* or *VBUS* off. Hold the XIAO's **BOOT** button while plugging it in, and run:

```
idf.py build flash monitor
```

**Test:** the PC finds a camera and shows its picture.

> **If it does not work:** the robot also runs without a camera and turns to voices instead. Set `eyes: { enabled: false }` under `robot` in `buddy.yaml` and carry on.

## 7. The switch, the ears and the light

![Wiring](pictures/wiring.png)

Wire this up loose on the bench, following the drawing. Wires that go to the neck can be short pieces for now. First join the **guard board to the base board**: 5 V (B08) and two GND wires (B10, B27).

**The switch** has six legs in two rows of three. Each row is one side. The middle leg connects to the outer leg that the lever points *away* from; check this with the meter.

| | Middle leg | Outer leg, LIVE | Outer leg, PRIVATE |
|---|---|---|---|
| Side 1 | 12 V, the grey wire from the heat cut-out | 12 V terminal of the microphone board | nothing |
| Side 2 | 5 V from fuse F1 | camera wire to the head | base board: red light and sense wire |

**Test T4,** before the microphone board is joined:

| | Wire to the microphone board | Camera wire | Sense wire |
|---|---|---|---|
| LIVE | 12 V | 5 V | 0 V |
| PRIVATE | 0 V | 0 V | about 3.1 V |

If the sense wire shows more than 3.4 V, stop: it would harm the computer.

Now add these, unplugged each time:

1. **Microphone board.** 12 V and GND to its screw terminal. **It has no protection against swapped wires, so check plus and minus twice.** Join the ring with the 24-pin flat cable. Solder the speaker's two wires to the pads beside the speaker socket.
2. **Its USB plug** gets three wires only: D+ (green), D− (white), GND (black). **No 5 V wire.** With one, the switch would not turn the microphones off.
3. **The camera's USB plug** also gets only those three. The camera is powered by the orange wire on its 5V pin. The empty 5 V pad of this plug is live, so cover it with heat-shrink.
4. **The light strip.** Cut 70 lights (437.5 mm). Follow the arrow: data goes in at the start. The 470 µF capacitor sits right there, stripe to GND, legs in heat-shrink. **Fuse F5 (0.5 A)** goes into its red wire.

**Test T4b.** Join both USB plugs to the hub, and the hub to any computer. Flip the switch ten times. In LIVE the computer finds a sound device and a camera every time; in PRIVATE both vanish.

> **If the microphones do not appear** without 5 V on their USB plug, fit wire X1 from `wiring.pdf`: a 10 kΩ resistor from the switch. It is dead in PRIVATE too, so the switch still works. The board's maker says it is not needed.

## 8. The motors, on the bench

**Power for the computer changes here.** From now on it is fed through the 2 × 10 plug.

> **Never plug anything into the computer's USB-C socket again while the plug is on.** Two supplies would push against each other. Put tape over the socket.

1. Make the plug: nine ready-crimped wires, cut in half, in holes 2, 4, 6, 8, 9, 10, 11, 12 and 19. Cut off pin 7 of the strip and fill hole 7 with glue, so the plug fits only one way. Solder the other ends to the head board.
2. Solder **fuse F4 (4 A)** between the guard board (B26) and the two head pads of the base board (B30). Then join the head board's 5 V and GND to the base board with four short 22 AWG wires: the two red ones start at those head pads, nowhere else.
3. **Test T8.** Switch on, log in, and run `vcgencmd get_throttled`. It must say `0x0`.
4. **Number the servos.** Both leave the factory as number 1, so do them one at a time. Join the first to the head board and run `deskbuddy calibrate pan-servo`. It turns slowly to its middle. Write PAN on it and do not turn its horn any more. Unplug, join only the second, run `deskbuddy calibrate tilt-servo`, and write TILT on it.

**Test T10.** With both joined one after the other, `deskbuddy check` finds number 1 and number 2.

> **An open guess.** Joining the servos with a single resistor is popular, but it is not their maker's own circuit. If no servo answers, use the U2D2 adapter from the parts list on the hub's free port and set `echo: false` under `neck` in `buddy.yaml`.

## 9. The neck

![The neck](pictures/neck.jpg)

1. Cut the **ten neck wires, 45 cm each**: red, red, black, black (22 AWG), orange (26 AWG), green, white, blue, purple and yellow (30 AWG). Twist green and white together, about one turn a centimetre. Mark both ends.
2. Both openings the wires pass through have round edges: the narrow slot in the neck and the hole in the body's deck. Sand them until nothing catches on a piece of cloth. This soft insulation cuts easily.
3. Slide the **pan motor**, with its horn, into the neck from the right. Feed the ten wires up through the narrow slot on the left. Two M2 × 8 screws at the front, from above.
4. Fit the **slot cover** behind it: two M2 × 8 screws, which share the motor's rear holes.
5. Drop an **M3 nut** into its pocket. Lower the **tilt motor**, with its horn, between the tall cheek and the short post. Four M2 × 8 screws from the left, one from the right.
6. Join the two motors with one of their own cables. Put a second cable into the tilt motor's free socket; it goes to the head later.
7. Press the **ball bearing** into the yoke's left wall, from inside. Lower the yoke over the motor. Right side: four M2 × 8 into the horn. Left side: one M3 × 8 through the bearing into the nut.

**Test:** the yoke nods freely by hand and has no play.

## 10. The base

![Inside the base](pictures/inside-base.jpg)

**The body.**

1. Stick the **slippery tape** in the round seat of the deck, and glue the thin dark **skin** on, notch at the back.
2. Lower the **neck** into the body, facing forward, and feed the wires down the hole. Under the turntable the wires lie in **one loose loop, in two layers**: the four thick ones flat side by side, the six thin ones on top. Do not tie them there.
3. Turn it over. Four M2 × 8 screws go through the body into the horn.
4. **The switch.** Take its nut off and hang it loosely on the lever. Bring the switch up from below, about 1 cm further in than its place, so that the bracket sits between switch and nut. Push it straight out and tighten the nut. Push the **cap** onto the lever with a drop of glue. Glue the red light behind the small hole beside it.
5. The **microphone ring:** microphones toward the four holes. Hold it at a slant, push the side with its socket under the small hook, then swing it up onto the three pins. Small pieces of 0.8 mm foam tape hold it, none at the hook.

**Test:** turn the neck by hand. It stops by itself at about 157 degrees on each side, and the wires stay loose all the way.

**The floor.**

6. Press the **glow ring** into its groove. Stick the **light strip** around the inside, its start where the picture shows it. The capacitor lies on foam tape in its small cradle, both legs in heat-shrink. Click the small **lid** in from below.
7. Plug the USB plug into the **microphone board**, then screw the board down: four flat M3 × 10 from below, nuts on top. Four **M3 inserts** in the floor stay empty: they are for a later helping hand.
8. **USB-C board:** four M2.5 × 6. **Base board:** two M2.5 × 6 with washers. Lead its wires off to the sides, because there is only 2.9 mm above its front half.
9. **Heat cut-out and guard board:** lay Q1, the big black part of the guard board, with its metal side on the cut-out, and join the two with a 2 cm piece of the widest heat-shrink. Its metal carries 5 V, so none of it may stay bare. The cut-out goes flat into its pocket, the guard board gets one M2.5 × 6. The three fuses lie in their wires, flat on the floor, each held by a strip of tape: F3 beside the USB-C board, F4 along the front edge of the base board, F5 at the far left, behind the capacitor.
10. **The 5 V regulator** stands on two **nylon** spacers: two flat M2 × 4 from below, two M2 × 4 from above, finger tight plus a quarter turn. Its row of wire holes points to the back. It gets hot, so keep wires off it. Metal spacers would lead that heat straight into the floor.
11. Stick the **speaker** in its place with foam tape, under the two small stops, side opening toward the slots.
12. Stick **12 rubber feet** in the round marks underneath. The steel weights come last, after the wiring (step 13).

## 11. The head

![Inside the head, from behind](pictures/inside-head.jpg)

1. Lay a soft cloth on the table. The **screen** goes into the **black front** from the front, level with the two strips. Push in the two small power and touch plugs. The power plug has little room: leave its shell off and use heat-shrink.
2. Put the **camera** in its place, looking through the hole in the upper strip.
3. Pass the cables through the **head frame** and lay it on. First 7 M2.5 × 6 screws into the black front, then 6 with washers into the screen's posts. Two of the eight posts stay empty. Tighten the last six a little at a time: glass does not like force.
4. **Camera board** on thin foam tape, between the low walls of its platform. **Head board** first: two M2.5 × 6. Then the **USB hub**: four M2.5 × 6. Foam tape under the **buzzer**, and click it into its clip.
5. The **computer** goes in from the left between the two arms, cooler outward. Two flat clips hold it, with four M2.5 × 6 screws. Push in the picture plug, the USB plug and the 2 × 10 plug.
6. Clean glass and strips, and lay on the clear **front film**. Cut it along `enclosure/front-film.dxf`, or around the printed `film-template.stl`. Start at the top and push the bubbles out sideways.

## 12. Wire it up and test it open

Everything is still open now: the floor beside the body, the head in front of the robot on its cloth.

1. Solder the lower ends of the neck wires to the base board, as numbered N1 to N10 in `wiring.pdf`.
2. Crimp the upper ends: four thick wires into the 4-pin plug, six thin ones into the 6-pin plug. The thin wires need the small contacts.
3. Tie the bundle once above and once below the neck, so a pull never reaches a solder joint.

Then, one after the other:

| Test | Do | Must show |
|---|---|---|
| T6 | meter on *continuity*, along each neck wire | each beeps only to its own end |
| T7 | from the hub's 5 V pads to the USB wires | no beep anywhere |
| T9 | `deskbuddy calibrate ring`, light low | 5 V on the base board above 4.85 V |
| Loudness | meter in the 12 V wire to the microphone board, `deskbuddy calibrate voice` | the loudest clean tone at 0.30 A or less |
| T11 | everything at once: talk, move, light | 2.0 A or less at 12 V, 4.65 V or more at the computer |
| T12 | switch to PRIVATE | 0 V at the microphone board and at the camera |

`deskbuddy check` should say ok on every line that is joined. In PRIVATE, *microphones* and *camera* must fail.

> **What the red light proves.** It is wired to the camera's side of the switch. It does **not** prove that the microphones' side opened. The meter does, so do T12 with care, once.

## 13. Close it

1. Unplug the supply, and take the two neck plugs off the head board again.
2. **Weights.** First cover every bare solder joint nearby with tape. Then 20 steel weights of 5 g go into the seven walled pockets, stacked as in the picture. In the narrow front pocket two stand on edge. If a stack comes out higher than drawn, leave its top piece out: the body must close without force.
3. Lay the **floor** in, check that no wire is pinched, and close it with four flat M3 × 10 screws.
4. Turn the yoke level. Lower the **shell** straight down over the neck, and pull the ten wires and the servo cable out through its open front.
5. Lay the head on its cloth in front of the robot and plug the wires in again.
6. Push the **head** straight in from the front. Its tongue runs into the yoke's two rails. Tuck the wire loop behind the computer.
7. Two **M3 × 8** screws from behind hold everything.

**To open it again,** undo just those two screws and slide the head out.

**Test:** turn and tilt the head slowly by hand, from stop to stop. Nothing may pull, rub or click.

**Heat test.** Tape two thermometer probes to the closed base: one underneath, at the two regulator screws, one on top of the base right above them. Run test T11 for an hour. In a room of 25 °C both must stay **below 60 °C**, and the robot must not switch itself off. The estimate for the top is 62 to 68 °C at full load, so it may well fail the first time. Then set a lower `brightness` for the ring in `buddy.yaml` and test again. Do not use the robot before it passes.

> **If the robot switches itself off and comes back later,** the heat cut-out has opened. It opens at about 75 °C and closes again when it is cool. Unplug the robot and find the cause before using it again.

## 14. First start

Stop the robot program first, because only one program can use the motors: `systemctl --user stop deskbuddy`. Then go down this list.

| Command | What to do | Why |
|---|---|---|
| `deskbuddy check` | read each line | finds a loose plug now, not later |
| `deskbuddy calibrate neck` | hold the head straight, then to its left, then up | the head learns its middle and its limits. Go slowly: looking down, the stop is only a few degrees past the limit |
| `deskbuddy calibrate ears` | speak from the front, then from its left | voices get the right direction |
| `deskbuddy calibrate ring` | move one light until it sits at the front | the glow points at whoever speaks |
| `deskbuddy calibrate eyes` | sit still for a few seconds | it learns how wide the camera sees |
| `deskbuddy bench` | nothing | how fast it hears and speaks by itself |

Then `systemctl --user start deskbuddy`, and say:

* "**Hey buddy**, set a timer for one minute."
* "**Hey buddy**, quiz me on French."
* "**Hey buddy**, look at me." It should turn to the speaker, and up or down to the face.

Enter a name, town and time zone in `~/.config/deskbuddy/buddy.yaml`, and restart the robot. Every line of that file is explained in place.

## 15. The hub

The robot works alone. The hub makes it quicker, gives it a language model, and holds the accounts. It needs Docker and about 5 GB of memory, for example a small virtual machine or a PC that stays on.

1. Copy the `software` folder there, and in `software/deploy/hub`:

```
mkdir -p config/secrets data models
cp ../../config/buddy.example.yaml config/buddy.yaml
docker compose run --rm hub fetch hub
```

2. In `config/buddy.yaml`, put the machine's address first under `hub: names:`, for example `[192.168.1.20, buddy-hub.local]`.
3. **Introduce them.** On the robot run `deskbuddy pair`. It shows a key. On the hub:

```
docker compose run --rm hub pair THE-KEY-FROM-THE-ROBOT
docker compose up -d
```

4. Copy the line the hub printed, paste it into the robot, and start the robot again. That line holds a password, so do not save it anywhere.

**A language model.** Put `ANTHROPIC_API_KEY=…` in `config/secrets/brain.env` for Claude. For a model on a local graphics card, put its address and name under `brain: others: home:`. With both, the robot uses Claude first and the local model when the internet or the $3 a day runs out.

**Test:** `deskbuddy check` on the robot now has a *hub* line. Then unplug the hub in the middle of a quiz: the robot should carry on by itself in under six seconds.

## 16. Accounts, one at a time

Add one, try it, then add the next. Each has one small file in `secrets/`; the table in `config/secrets.example/README.md` says where each value comes from.

| Service | Switch it on | First thing to try |
|---|---|---|
| Phone messages | `phone.env`, and the *ntfy* app | "Send this list to my phone" |
| Calendar | `servers: calendar: enabled: true`, then `deskbuddy google` | "What's tomorrow?" |
| Email | `servers: mail:` and an **app password** | "Any new mail?", then a test letter **to the same address** |
| Shopping | set the three spending limits first | "Add a USB cable to my cart, up to 12 dollars" |
| Coding agents | `deskbuddy keys`, and `config/bridge.example.toml` | "Ask Claude Code what the docs say about backups" |

> **How shopping works.** The robot never orders. It keeps the list and the price limits, asks for a held finger, and sends the links to a phone. The purchase itself is made **by hand** in the shop. Amazon has no public way for a home robot to order, and its rules on outside assistants are strict.

## 17. Smoke tests

All of these should pass before everyday use. The full list, with limits, is in section 6 of `SPEC.md`.

* **Privacy.** On PRIVATE: red light on, 0 V at the microphones and at the camera, eyes closed. Saying "hey buddy" does nothing.
* **Approval.** Dictate a test email to the account's own address. Say "no" once, then "yes". It must arrive once, exactly as shown.
* **Money.** Put something in the cart and say "yes, buy it". It must refuse the spoken yes and ask for a finger.
* **Motion.** Hold the head gently: it gives way within a second and says so.
* **Heat.** After an hour of talking, `vcgencmd measure_temp` stays below 80 °C, and no part of the shell feels hot.
* **Speed.** After twenty questions, `deskbuddy timings` says 2.5 seconds or less with the hub.
* **Alone.** Switch off the hub and the Wi-Fi: cards, timers and lists still work.
* **After a week.** Open the base once. Look along the ten neck wires where they enter and leave the turntable: no rubbed or cut insulation. Look again every few months. If there is any, put `pan_limit: 90` under `neck:` in `buddy.yaml`, so the head turns less far. Weights, speaker, microphone ring and capacitor must still sit tight, and nothing may look brown or soft around the regulator, the guard board and the fuses. Printed hooks and stops catch these parts if the tape lets go, but they would rattle.

## 18. Troubleshooting

| Symptom | Check |
|---|---|
| Nothing at all | hot? Let it cool: the heat cut-out opened. Then, unplugged, fuses F3 and F4 with the meter on *continuity*. Then 12 V after the HUSB238 and 5 V on the guard board |
| A fuse blew | find out why before fitting the spare. Never fit a bigger one |
| It cuts out the moment it is plugged in | the guard board has tripped: measure the regulator alone (test T2) |
| Only the light ring is dark | fuse F5, then the direction of the strip's arrow |
| The computer runs, the screen is black | its *Power* plug, then the flat ribbon, then the screen description in step 3 |
| The picture stands on its side | `transform 90` or `270` in `~/.config/kanshi/config` |
| Touch lands in the wrong place | step 3, last test: choose the touch screen in Control Centre |
| It restarts when the head moves | 5 V at the computer in test T11; all four thick neck wires |
| "The pan servo is not answering" | its number (step 8), the plug, resistor R1. If nothing helps, use a U2D2 adapter and set `echo: false` |
| It hears nothing | the switch, then the USB plug in the base |
| It looks to the wrong side | `deskbuddy calibrate ears` again, in a quiet room |
| It answers itself | `echo_cancelled` must be `true`, and the speaker must hang on the microphone board |
| "The pan joint reads … outside its range" | it was turned by hand while off. Point the head forward and restart |
| It turns in little jerks | dust or a crease in the slippery tape; then lower the turning speed in `buddy.yaml` |
| It tips when the screen is tapped | the weights in the base; swap the rubber feet for sticky gel pads |
| Short French words are misheard | normal for very short phrases; say the whole line |
| The screen glows in a dark room | normal: it is an IPS screen, not OLED, so nothing can burn in. Lower `night` under `screen` |
| Anything else | `journalctl --user -u deskbuddy -n 100` |

**Updating:** copy the new `software` folder over the old one and run `bash deploy/install.sh` again. Settings, cards and keys stay.

## 19. Adding an arm later

The robot is ready for an arm, but the arm itself is not designed yet.

* **Four threaded places** in the floor hold a plate under the base.
* **A covered opening** in the floor has a spare servo plug: GND, 5 V, data.
* **There is no spare power for it today.** An arm needs its own share of the current, or a 12 V supply with 3 A.

## All the screws

| Count | Screw | Where | Comes from |
|---|---|---|---|
| 17 | M2 × 8 self-tapping, pan head | from below through the base body (4); right wall of the yoke (4); roof of the neck; the two rear ones also hold the slot cover (4); left cheek of the neck (4); right post of the neck (1) | in the servo boxes |
| 2 | M2 × 4 machine screw, pan head | 5 V regulator (2) | parts list |
| 2 | M2 × 4 machine screw, flat head (DIN 965) | floor (2) | parts list |
| 30 | M2.5 × 6 pan head | head frame, each with a washer (6); head frame, sunk heads (7); USB hub (4); soldered head board (2); two computer clips (4); USB-C power board (HUSB238) (4); soldered base board, each with a washer (2); soldered guard board (1) | parts list |
| 3 | M3 × 8 pan head | left pivot, through the ball bearing (1); back of the head (2) | parts list |
| 8 | M3 × 10 flat head (ISO 10642) | floor (4); microphone sound board (4) | parts list |
| 5 | M3 nut (ISO 4032) | four under the microphone board, one in the neck | parts list |
| 10 | M3 heat-set insert, 4.6 across x 5.7 long, 4.0 hole | base body (4), floor (4, for a later arm), back of the head frame (2) | parts list |
| 8 | M2.5 washer, 6 across x 0.5 | six at the screen, two at the base board | parts list |
| 2 | Nylon spacer M2 × 5, inside thread both ends, 4 across flats | under the 5 V regulator | parts list |
