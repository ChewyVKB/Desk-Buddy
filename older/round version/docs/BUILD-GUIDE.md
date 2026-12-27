# Desk Buddy

![Desk Buddy](pictures/hero.jpg)

A round robot that sits on your desk, looks at whoever is talking, and helps with school, French and errands. It is 15 cm tall. Everything you see is printed at home, except the glass.

**Before you start.** This guide comes from a finished 3D model and finished software, but **nobody has built this robot yet**. Purple boxes hold warnings and the parts that are still a guess. Do the steps in order: the early ones settle the biggest guesses while everything is still on the bench.

| You need | |
|---|---|
| Time | two printing days, two evenings of building, one evening of setup |
| Printer | bed of 150 × 150 mm or larger |
| Tools | soldering iron, multimeter, small Phillips and hex drivers, side cutters, tweezers |
| Skills | you have soldered before |
| Shopping | `parts-list.xlsx`, about $460 |

> **Three rules.** Unplug before you touch a wire. Measure a voltage before you connect it. Never plug a servo in or out while it has power.

![All the parts](pictures/exploded.png)

## 1. Print the parts

PETG for everything, 0.4 mm nozzle, 0.2 mm layers. The shell and the base are what you look at: print those two slowly, with 0.12 mm layers if you have the patience.

| File | Part | Colour | Way up | Supports | Weight |
|---|---|---|---|---|---|
| `shell.stl` | Head shell | warm white | face opening down | yes, inside | 71 g |
| `body.stl` | Base | warm white | bottom rim down | yes, inside | 43 g |
| `cover.stl` | Slot cover | warm white | right edge down, brim | a little | 9 g |
| `cap.stl` | Switch cap | warm white | open end down, brim | no | <1 g |
| `face.stl` | Face plate | black, glossy | front down | yes, under the four ears | 7 g |
| `frame.stl` | Head frame | dark grey | screen side down | some | 40 g |
| `neck.stl` | Neck | dark grey | turntable down | yes, under the roof | 17 g |
| `floor.stl` | Floor | dark grey | flat underside down | no | 32 g |
| `skin.stl` | Dark ring | dark grey | flat, one 0.3 mm layer | no | 2 g |
| `glow.stl` | Glow ring | clear | top edge down | no | 3 g |

The files are in `enclosure/print`, already turned the right way up. Together they weigh about 220 g before supports.

Walls: four, but three for the clear ring, the black plate and the cap. Infill: 20 % for the shell, 25 % for the base, 40 % for frame and plate, 50 % for the neck, 60 % for the floor.

* **Hiding the bezel.** The black plate must look like the glass. Print it face down on a smooth, shiny bed. For a perfect finish, cover plate and screen edge with one piece of glossy black film, cut along `enclosure/face-film.dxf` or the 1:1 `face-film.svg`.
* **Smooth pebble.** Sand the shell with 240 and 400 grit, then one thin coat of matte paint. Skip it and it still looks good, with fine lines like a record.

Press the six brass inserts in with the soldering iron at about 230 °C: four in the base's columns, two in the arms at the back of the frame. Go slowly, and stop when they are level.

## 2. The computer, on the bench

Do this first, with nothing built. If the screen lights up here, the riskiest guess in the whole design is settled.

1. Press the CM5 onto the Waveshare board, then the cooler onto the CM5. Solder the 40-pin header to the board, pins on the side **away** from the CM5. Pins 1 to 20 are enough.
2. On your PC, open **Raspberry Pi Imager**. Choose *Raspberry Pi 5*, then *Raspberry Pi OS (64-bit)*, the normal one with desktop. In the settings give it a name, a user, your Wi-Fi and *Enable SSH*. Write the card and put it in the board.
3. Connect the screen with the 22-pin flat cable from its box, and its small power cable to pins 2 (5 V) and 6 (GND).
4. Power the board through its own USB-C plug for now. The first start takes a minute or two.
5. Copy the `software` folder to it, log in over SSH, and run:

```
cd software
bash deploy/install.sh
sudo reboot
```

The round screen should show the face within a minute or so of the restart.

> **No picture?** Move the flat cable to the other 22-pin plug and add `,dsi0` to the end of the `dtoverlay=vc4-kms-dsi-waveshare…` line in `/boot/firmware/config.txt`. Check that the cable's contacts face the contacts in the plug. If neither plug works, stop here and buy nothing more: this pairing is the design's first unproven assumption.

**Test:** touch the face. The eyes react and it says it is listening, or shows it in writing while there are no microphones.

## 3. Power, on the bench

Work with the supply **unplugged** and measure before you connect anything. Every later step trusts these two voltages.

1. On the **HUSB238** board, cut the 5 V jumper and close the 12 V jumper with solder. Plug in the Raspberry Pi supply and measure its output: **11.4 to 12.6 V**. If it says 5 V, the jumper isn't closed.
2. Solder short wires from its output to the **Pololu** input (VIN, GND). Measure the Pololu output: **4.9 to 5.2 V**.
3. Make the **5 V hub**: a small joint, or a strip of perfboard, where the regulator's 5 V feeds these four:
   * two wires to the head (26 AWG each)
   * switch, side 2, middle pin
   * level shifter, pin 14, and the glow ring
4. Do the same for GND. Two of the GND wires go to the head.

**Test:** with the meter on *continuity*, check that 5 V and GND don't touch, and that 12 V and 5 V don't touch. Then power it for a minute: nothing should get warm.

## 4. The ears and the privacy switch

![Wiring diagram](pictures/wiring.svg)

**The switch** has six pins in two rows of three. Each row is one side. The middle pin connects to the outer pin that the lever points *away* from; check yours with the meter.

| | Middle pin | Outer pin, LIVE | Outer pin, PRIVATE |
|---|---|---|---|
| Side 1 | 12 V from the HUSB238 | 12 V screw terminal of the microphone board | nothing |
| Side 2 | 5 V | camera wire to the head | red light |

1. **Red light.** From *side 2, PRIVATE*: a 330 Ω resistor, then the long leg of the LED; its short leg goes to GND.
2. **Sense wire.** From the same switch pin: 1.8 kΩ to a point, and from that point 3.3 kΩ to GND. The sense wire starts at the point. Flip the switch and measure there: **3.0 to 3.4 V** in PRIVATE, 0 V in LIVE. Never connect it to the computer above 3.4 V. If you read 5 V, the 3.3 kΩ resistor has no contact with GND; near 1.8 V, the two resistors are swapped.
3. **Microphone board.** 12 V and GND to its green screw terminal. Join the ring with the 24-pin flat cable. Plug the speaker into the small JST socket. If you join a speaker whose wires differ, plus goes to plus.
4. **Its USB cable** carries only three wires: D+ (green), D− (white) and GND (black). **Cut the red wire and insulate it.** With the red wire connected, the switch would not turn the microphones off.
5. **Glow ring.** Cut 56 lights from the strip. Level shifter SN74AHCT125N: pin 14 to 5 V; pins 7 and 1 to GND; pin 2 takes the ring-light wire from the head; pin 3 goes through 330 Ω to the strip's data input (follow the arrow). Tie the unused inputs, pins 4, 5, 9, 10, 12 and 13, to 5 V. Put the 470 µF capacitor across the strip's 5 V and GND, stripe to GND.

**Test, before anything is closed up.** Connect the board's USB to the computer, and the sense and light wires to pins 11 and 19 (plus GND). Then:

```
deskbuddy check
```

The lines *microphones*, *sound*, *glow ring* and *privacy switch* should say ok. Flip the switch to PRIVATE: the red light comes on, the face closes its eyes, and with the meter on the microphone board's 12 V terminal you read **0 V**.

## 5. The neck

![The neck](pictures/neck.png)

**Give the servos their numbers.** Both leave the factory as number 1, so do them one at a time, on the bench.

1. The servo's plug has three pins: GND, 5 V, data. On the computer's header, join **pin 8 through a 1 kΩ resistor** and **pin 10 directly** to the data wire. 5 V and GND come from your 5 V hub.
2. Connect only the first servo and run `deskbuddy calibrate pan-servo`. It turns slowly to its middle. Write PAN on it, and don't turn the horn any more. Unplug the power, connect only the second, and run `deskbuddy calibrate tilt-servo`. Write TILT on it.
3. From now on both hang on the same three wires, one after the other.

> **One guess here.** The one-resistor connection is popular but isn't ROBOTIS's own circuit. If no servo answers, use their U2D2 USB adapter and set `echo: false` under `neck` in `buddy.yaml`.

**Put the neck together.**

1. Press one **M3 nut** into the six-sided pocket at the top of the neck's upright, on the inner side. The tilt servo will hold it in.
2. Lay the **tilt servo** (marked TILT) against the upright, horn facing away from it. Four M2 × 6 screws, from the outside.
3. Slide the **pan servo** (marked PAN) into the box from its open end, horn down. Two M2 × 6 screws go through the front of the roof. The two at the back also hold the **slot cover**: use M2 × 8.
4. Plug a servo cable from the pan servo to the tilt servo, and a second one into the tilt servo's free socket. That one goes to the computer.
5. **Nine wires** go from the base to the head, 45 cm each. Thicker ones (26 AWG): 5 V twice, GND twice. Thin ones (30 AWG): D+ and D− twisted together, camera 5 V, ring light, sense. Mark both ends of each. Lead them up through the oval hole in the turntable and out of the small window at the back.
6. Glue the thin **dark ring** onto the base and stick the **slippery tape** onto the raised lip in the middle.
7. Lead the lower ends of the wires down through the slot in the base's round well. Turn the base so that its USB-C opening is at the back, and lower the neck in with the slot cover at the back too; it only fits facing forward. Leave one loose loop of wire in the well.
8. From below, four **M2 × 6** screws go through the base into the horn. Do this now: the floor will cover them.

**Test:** turn the neck slowly by hand. It stops by itself at about 157 degrees on each side, and the wires stay loose all the way.

## 6. The camera

The small camera computer is turned into an ordinary USB webcam. This uses Espressif's own example; nobody has tried this exact pair for this guide, so test it before you glue anything.

1. Swap the camera that came on the XIAO for the **OV5640**: lift the black latch, slide the old cable out and the new one in, close the latch.
2. On your PC, install Espressif's **ESP-IDF** and get the example `usb_webcam` from their `esp-iot-solution` repository (folder `examples/usb/device/usb_webcam`).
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

5. Choose *isochronous* transfer. Then hold the XIAO's **BOOT** button while you plug it in, and run:

```
idf.py build flash monitor
```

6. **Its wires in the robot:** D+ and D− to the USB hub, GND, and the switched camera 5 V to the XIAO's 5V pin through the 1N5817 diode (stripe toward the XIAO). Leave the hub's red wire off, for the same reason as before.

**Test:** the switch on LIVE, then `deskbuddy check`. The *camera* line should give a size and about 15 pictures a second. On PRIVATE it must fail.

> **It doesn't work?** The robot is happy without a camera and turns to voices instead. Set `eyes: { enabled: false }` under `robot` in `buddy.yaml` and carry on.

## 7. Closing it up

![Inside the base, from below](pictures/inside-base.png)

**The base, upside down.**

1. The **privacy switch** goes in first. Take its nut off and hang it loosely on the lever. Hold the switch 1 cm further in than its place, lower it so that its bracket sits between switch and nut, and push it straight outward. If the slot is tight, file it a little. Hold the nut with pliers and tighten it. Glue the red LED behind the small hole beside it. Press the cap onto the lever.
2. Screw the **microphone ring** under the deck with three M2 × 3 screws, microphones under the four small holes.
3. On the **floor**, screw down the microphone board (four M3 × 8 countersunk, nuts on top) and the USB-C board (four M2.5 × 6). Stick down the regulator and the speaker with thin foam tape, speaker facing the slots.
4. Stick the **steel weights** where the picture shows them: three stacks of four, and one piece on each end of the speaker. The robot is light, and without them a tap on the screen could tip it.
5. Wrap the **light strip** around the floor's inner wall and lay the clear **glow ring** on the rim.
6. Join the nine wires to the base's parts, following the wiring diagram. Tape every joint.
7. Close the floor with four M3 × 10 countersunk screws, and stick on the six rubber feet.

![Inside the head, from behind](pictures/inside-head.png)

**The head.**

1. Press the **bearing** into its seat in the frame. Lower the frame over the neck: the servo horn on one side, the bearing on the other. Four M2 × 6 screws go into the horn, one M3 × 8 through the bearing into the nut. Snug, not tight: the head must tilt freely. If the bearing side is stiff, sand the small raised ring a little.
2. Put the **camera** into its place at the top of the frame, looking forward. Stick the camera computer, the buzzer and the USB hub where the picture shows them.
3. Drop the screen into the **face plate** from the front, so the plate's thin ears lie behind the glass. Set both onto the frame. Four M4 × 6 screws from behind hold all three together. The ears are delicate until then. If you use the black film, it goes on now.
4. Take the cooler and the CM5 off their board again: they cover its screws. Fix the board to the four posts with M2.5 × 6 screws, then press the CM5 and the cooler back on. Connect the flat cable, the screen's power cable, the servo cable, the hub and the nine wires.
5. Slide the **shell** on from behind. Two M3 × 8 screws hold it.

**Test:** before the shell goes on, turn the head by hand from stop to stop, and tilt it both ways. No wire may pull or catch. Then run `deskbuddy check` once more.

## 8. Waking it up

Stop the robot program first, because only one program can use the motors: `systemctl --user stop deskbuddy`. Then go down this list.

| Command | What you do | Why |
|---|---|---|
| `deskbuddy check` | read each line | finds a loose plug now, not later |
| `deskbuddy calibrate neck` | hold the head straight, then to its left, then up | the head learns its middle and its limits |
| `deskbuddy calibrate ears` | speak from the front, then from its left | voices get the right direction |
| `deskbuddy calibrate ring` | move one light until it sits at the nose | the glow points at whoever speaks |
| `deskbuddy calibrate eyes` | sit still for a few seconds | it learns how wide the camera sees |
| `deskbuddy bench` | nothing | how fast it hears and speaks by itself |

Then `systemctl --user start deskbuddy`, and say:

* "**Hey buddy**, set a timer for one minute."
* "**Hey buddy**, quiz me on French."
* "**Hey buddy**, look at me." It should turn to you.

Fill in your name, town and time zone in `~/.config/deskbuddy/buddy.yaml`, and restart it. Every line of that file is explained in place.

## 9. The hub

The robot works alone. The hub makes it quicker, gives it a language model, and holds your accounts. It needs Docker and about 5 GB of memory: a small virtual machine on Proxmox is right.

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

4. Copy the line the hub printed, paste it into the robot, and start the robot again. That line holds a password, so don't save it anywhere.

**A language model.** Put `ANTHROPIC_API_KEY=…` in `config/secrets/brain.env` for Claude. For a model on your own graphics card, put its address and name under `brain: others: home:`. With both, the robot uses Claude first and your own card when the internet or the $3 a day runs out.

**Test:** `deskbuddy check` on the robot now has a *hub* line. Then unplug the hub in the middle of a quiz: the robot should carry on by itself in under six seconds.

## 10. Accounts, one at a time

Add one, try it, then add the next. Each has one small file in `secrets/`; the table in `config/secrets.example/README.md` says where each value comes from.

| Service | Switch it on | First thing to try |
|---|---|---|
| Phone messages | `phone.env`, and the *ntfy* app | "Send this list to my phone" |
| Calendar | `servers: calendar: enabled: true`, then `deskbuddy google` | "What's tomorrow?" |
| Email | `servers: mail:` and an **app password** | "Any new mail?", then a letter **to yourself** |
| Shopping | set your three limits first | "Add a USB cable to my cart, up to 12 dollars" |
| Coding agents | `deskbuddy keys`, and `config/bridge.example.toml` | "Ask Claude Code what the docs say about backups" |

> **How shopping works.** The robot never orders. It keeps the list and your price limits, asks for a held finger, and sends the links to your phone. **You** press Buy in the shop. Amazon has no public way for a home robot to order, and its rules on outside assistants are strict.

## 11. Smoke tests

Tick these off before you trust it. The full list, with limits, is in section 6 of `SPEC.md`.

* **Privacy.** On PRIVATE: red light on, 0 V at the microphones and at the camera, eyes closed. Saying "hey buddy" does nothing.
* **Approval.** Write yourself an email. Say "no" once, then "yes". It must arrive once, exactly as shown.
* **Money.** Put something in the cart and say "yes, buy it". It must refuse the spoken yes and ask for a finger.
* **Motion.** Hold the head gently: it gives way within a second and says so.
* **Heat.** After an hour of talking, `vcgencmd measure_temp` stays below 80 °C.
* **Speed.** After twenty questions, `deskbuddy timings` says 2.5 seconds or less with the hub.
* **Alone.** Switch off the hub and the Wi-Fi: cards, timers and lists still work.

## 12. When something is wrong

| You see | Look at |
|---|---|
| Nothing at all | 12 V after the HUSB238, then 5 V after the regulator |
| It restarts when the head moves | thin or long 5 V wires in the neck; use both pairs, 26 AWG |
| "The pan servo isn't answering" | its number (step 5), the plug, the 1 kΩ resistor. If the resistor trick won't work, use a U2D2 adapter and set `echo: false` |
| It hears nothing | the switch, then the USB cable to the base |
| It looks to the wrong side | `deskbuddy calibrate ears` again, in a quiet room |
| It answers itself | `echo_cancelled` must be `true`, and the speaker must hang on the microphone board, not on the headphone jack |
| "The pan joint reads … outside its range" | it was turned by hand while off. Point the head forward and restart |
| It tips when you tap the screen | the weights in the base; swap the rubber feet for sticky gel pads |
| Short French words are misheard | normal for very short phrases; say the whole line |
| The screen glows in a dark room | normal: it is an IPS screen, not OLED. Lower `night` under `screen` |
| Anything else | `journalctl --user -u deskbuddy -n 100` |

**Updating:** copy the new `software` folder over the old one and run `bash deploy/install.sh` again. Your settings, cards and keys stay.

**This guide as a PDF.** Change `BUILD-GUIDE.md`, then run this in the `docs` folder, with Pandoc and WeasyPrint installed:

```
pandoc BUILD-GUIDE.md --from gfm --to html5 --standalone --embed-resources \
  --css guide.css --metadata title="Desk Buddy build guide" \
  --pdf-engine=weasyprint -o BUILD-GUIDE.pdf
```
