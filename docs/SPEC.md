# Desk Buddy: engineering specification

A robot with a wide touch screen for a face, 150 mm wide and 122 mm tall. It sits on a desk, looks at whoever is talking, helps with studying and languages, and runs errands after approval by finger. The step-by-step build is in `BUILD-GUIDE.md`, the sizes are in `blueprints.pdf`, and `DATA-SHEET.pdf` is the short version.

**How to read the labels.** *Measured* means it was run during this design, on a Windows PC, with the real software. *Vendor* means it was read on the maker's page on 26 or 27 December 2026. *Calculated* means worked out from the 3D model or from vendor figures. `[UNVERIFIED / ASSUMPTION]` means nobody has checked it yet; each one has a test in section 6. No physical robot has been built from these files yet, and no engineer has checked them.

## Defaults and options

The design uses these defaults. Every one can be changed without redesigning the rest.

| Input | Default used here | How to change it |
|---|---|---|
| Budget | About $830 in parts before shipping and tax, about $745 without camera, glow ring and other extras; tools are separate | `parts-list.xlsx` marks what can be left out |
| Printer | A closed FDM printer with a 180 × 180 mm bed that prints flame-retardant PC, or an open one with flame-retardant PETG | parts are separate STL and STEP files |
| Robot computer | Raspberry Pi Compute Module 5 Lite, 4 GB, wireless | 2 GB is too small for the robot's own speech models |
| Robot OS | Raspberry Pi OS 64-bit, Debian 13, with desktop | the installer refuses anything else |
| Display | 5.5 inch 16:9 touch IPS, 1440 × 2560, used on its side | the page scales; the front and the frame do not |
| Hub | One Docker container, 5 GB memory limit, on a home server or any PC | leave `hub.url` empty and the robot runs everything itself |
| Local language model | Optional, on a graphics card with 16 GB | any OpenAI-compatible server in `brain.others` |
| Default language model | `claude-opus-5-6`, $3 a day at most, then the local model | `brain.default`, `brain.fallbacks`, `daily_budget_usd` |
| Wake phrase | "hey buddy" | `speech.wake_phrases` |
| Spending caps | $60 an order, $100 a day, $250 a month | `servers.shopping` |
| Spoken approval | Allowed for letters and invitations, never for money or code | `robot.voice_may_approve: false` turns it off everywhere |
| Quiet hours | 22:30 to 07:30 | `quiet` |

## 1. System architecture and dataflow

### 1.1 Who does what

```
   ROBOT (edge)                     HUB (at home)                    CLOUD (optional)
 +------------------------+      +--------------------------+      +--------------------+
 | ears, wake word, VAD   |      | router: quick rules      |      | Claude             |
 | own speech models      | text |   -> chosen model        | HTTPS| other OpenAI-style |
 | voice, face, neck, eyes|<====>| tools over MCP           |<====>|   models           |
 | signs approvals        |  WSS | memory, cards, reminders |      | mail, calendar     |
 | small copy of the hub  |      | speech server            |      | weather, pictures  |
 +------------------------+      | door for coding agents   |      +--------------------+
     private signing key         +--------------------------+
     never leaves here              ^ MCP        | HTTP (key)
                                    |            v
                              Claude Code     bridge -> Claude Code, Codex
                              and Codex       in listed folders
```

| | Robot | Hub | Cloud |
|---|---|---|---|
| Sound | always; discarded unless it woke up | only a finished sentence, for transcription | never |
| Camera | faces are tracked on board | only a photo that was asked for | only that photo, if the model in use is a cloud one |
| Text | yes | yes | the conversation, if the model is a cloud one |
| Passwords and tokens | its signing key and the link key | one file per service | none |
| Works without the others | yes | yes | – |

### 1.2 Voice pipeline

```
mic ring -> XVF3800 (echo removed, beam) -> 100 ms blocks
  -> wake word (always on, about 3 MB model) --miss--> second look by the robot's own recogniser
  -> VAD: 0.9 s of silence ends the turn
  -> speech to text   hub first, robot's own model if it does not answer
  -> reflexes         "stop", "louder", "sleep": on the robot, no hub needed
  -> quick rules      timers, lists, cards, weather: no language model
  -> language model   streamed, cut into sentences
  -> text to speech   first sentence starts playing while the rest is written
```

| Stage | Setting or result | Status |
|---|---|---|
| End of turn | 0.9 s pause (`pause_ends_turn_seconds`) | setting |
| Speech to text (Parakeet TDT 0.6B v3, int8) | 0.41 to 0.45 s for a short sentence | measured, PC processor |
| Rules answer | under 0.01 s | measured |
| First sound of the answer (Supertonic 3) | 0.8 to 0.9 s later | measured, PC processor |
| **End of speech → first sound, no language model** | **2.1 to 2.3 s** | measured, PC processor |
| Same, with Claude | add its time to a first sentence | not measured: no API key was used |
| Same, on the robot's own processor | – | `[UNVERIFIED / ASSUMPTION]` run `deskbuddy bench` |

The microphone board removes the robot's own voice, so saying "hey buddy" interrupts it. In the test it fell silent about 0.7 s after the phrase ended.

### 1.3 Tracking loop

```
camera 12 fps -> YuNet face finder -> room angle ----+
mic ring 10 Hz -> direction of a voice --------------+-> who is speaking? -> eyes move first
                                                          |                    (screen, 25 Hz)
                                                          +-> head follows if more than 7 deg off
                                                              50 Hz, limits on speed and jerk
```

* Everything is kept in room angles, so people stay put while the head turns. The microphones sit in the base and never turn.
* The head follows sideways and up and down: ±150° of pan, −14° to +34° of tilt in software, one degree inside the mechanical limits.
* A voice nobody can be seen for turns the head toward the sound; the camera then takes over, also for the height of the face.
* It changes person only when the reason lasts, and ignores moves smaller than 7°, so it never dithers.
* The camera is 10 to 100 ms late, so each picture is matched with where the head was when it was taken.

| Simulated room, 8 runs, 24 turns | Result |
|---|---|
| Turn to a voice it cannot see | median 1.44 s, worst 1.68 s |
| Movement while someone sits still | 0.00° |
| Worst overshoot | 2.4° |
| Behind a person walking at 25° a second | median 11° (the eyes cover it) |

The face finder was also run on one real portrait photo: it found the face down to 18 pixels wide, and in a picture darkened to 15 %.

*The table was measured in simulation only.* The real servo, lens and room are tested in section 6.

### 1.4 Memory and search

| Layer | Where | Lives |
|---|---|---|
| Conversation | memory of the hub | until 20 quiet minutes have passed |
| Facts ("remember that…") | SQLite `facts` | until told to forget |
| Notes and class files (`.md`, `.txt`, `.pdf`) | SQLite `pieces`: 900 characters, 150 overlap | while the file is in the folder |
| Cards and every review | SQLite `cards`, `reviews` | always; copied to the robot |

Search joins exact words (SQLite FTS5) with meaning (vectors from any `/v1/embeddings` server in the house). Without that server, words alone still work.

### 1.5 Losing the hub or the internet

| What is missing | What happens |
|---|---|
| Internet | the router moves to a model marked `local: true`; mail, calendar and weather say they cannot be reached |
| Hub | after 4 s of silence the robot's own small hub takes over: cards, quizzes, timers, lists, reminders. An unanswered question is asked again |
| Hub is back | the robot finishes the sentence or exercise it is in, then merges. Every row has its own ID, so nothing is counted twice |
| Hub and local model | rules, cards and timers still work; anything else gets a plain "I cannot reach a language model" |
| A part of the robot | the rest starts without it, and `deskbuddy check` names it |

## 2. Hardware

*Vendor* values were read on the makers' pages on 27 December 2026. *Calculated* values come from the 3D model or from `wiring/budget.py`. Nothing in this section has been measured on a real robot.

### 2.1 Main parts

The full list with links and prices is in `parts-list.xlsx`.

| Job | Part | Why this one |
|---|---|---|
| Computer | Raspberry Pi CM5 Lite 4 GB (CM5104000) on Waveshare CM5-NANO-B | 56 × 41 mm, with a picture socket and pins; a normal Pi 5 does not fit beside the tilt servo |
| Cooler | Waveshare CM5-FAN-3007-B-5V, 55 × 40 × 13 mm | has a fan; the plain Raspberry Pi cooler has none |
| Screen | Waveshare 5.5inch 1440x2560 LCD, SKU 23112, IPS, 10-point touch | 16:9 with even, narrow edges: photos and films fill all of the lit area. IPS cannot burn in the way OLED can |
| Picture cable | Waveshare adapters 14527 and 22623 with a 20-pin ribbon, 20 cm | ordinary HDMI plugs do not fit in the head |
| Microphones, echo removal, amplifier | Seeed reSpeaker Flex XVF3800, circular 4-mic | reports the direction of a voice; ring and board are separate |
| Speaker | Same Sky CES-40277-44-L200, 4 Ω, 4 W | has its own sealed chamber and a side port |
| Camera | OV5640 autofocus on a Seeed XIAO ESP32-S3 Sense, as a USB webcam | camera head is 8.5 mm wide, so it hides in the black strip above the picture |
| Pan and tilt | 2 × ROBOTIS XL330-M288-T | serial bus, reports position, current and temperature |
| 12 V in | Adafruit HUSB238 USB-C board, from a Raspberry Pi 27 W supply | one ordinary cable |
| 5 V | Pololu D24V50F5, 5 A | servos, screen and computer from one rail |
| Glow ring | WS2812B strip, 2.7 mm wide, 160 a metre, 70 lights | fits behind a 3 mm line of light |
| Privacy switch | two-pole toggle, Adafruit 3220 | cuts power itself; no software involved |
| USB hub | Adafruit CH334F, 4 ports | joins touch, microphones and camera; one port stays free |
| LED level shifter | SN74AHCT125N | 3.3 V to 5 V data |

`[UNVERIFIED / ASSUMPTION]`, each settled by a test in the build guide before anything is closed:

| Doubt | Settled by |
|---|---|
| The CM5-NANO-B takes 5 V on header pins 2 and 4. Raspberry Pi allows it for the CM5; Waveshare's page does not mention it | T5 |
| The screen shows 1440 × 2560 at 50 Hz with the home-made screen description, through the flat ribbon | guide, step 3 |
| The screen's touch socket also feeds the panel (one private builder says so), so its cable has no 5 V wire | T3 |
| Microphone board and camera appear on USB without 5 V in the plug. Seeed says yes; Espressif's source code says yes | T4b |
| One-resistor servo line. Common, but not ROBOTIS's own circuit. Fallback: a U2D2 adapter | T10 |
| Espressif's USB webcam example runs on the XIAO with the pin table in the guide | guide, step 6 |
| Post positions of the screen (read from a photo, ±0.7 mm), cooler stack, steel weights, film thickness | guide, step 1 |
| Heat cut-out: size, 75 ± 5 °C, plastic case. Read on shop pages, no maker's data sheet | T0a, and measure it |
| The guard board trips below 7.5 V | T0b |
| Printed parts reach V-0 at 2 mm walls as the filament maker's test bars do | none at home; a test strip only shows if it keeps burning |
| Fast USB over 45 cm of thin twisted wire in a moving neck | long camera and sound test |

### 2.2 Power

![Power](pictures/power.png)

| 5 V load | Normal | Worst second | Basis |
|---|---|---|---|
| Computer at 1.8 GHz | 0.84 A | 1.24 A | vendor and review figures, scaled |
| Fan | 0.10 A | 0.22 A | assumed from its sister model |
| Screen | 0.44 A | 0.44 A | vendor |
| Two servos | 0.15 A | 0.90 A | limits 300 mA pan, 600 mA tilt, stored in the servos |
| Glow ring, 70 lights | 0.15 A | 0.30 A | brightness capped at 0.25 |
| Camera | 0.14 A | 0.35 A | vendor |
| Hub and touch | 0.10 A | 0.15 A | assumed |
| Red light, chips | 0.01 A | 0.02 A | calculated |
| **5 V rail, limit 5 A** | **1.93 A** | **3.62 A** | sum |
| Microphone board and speaker, 12 V | 0.15 A | 0.30 A | about 2 W of sound |
| **Wall supply, limit 27 W** | **12.5 W** | **23.7 W, 1.97 A** | 5 V regulator at 90 % |

If the regulator reaches only 85 %, the worst second is 24.9 W or 2.07 A; the supply gives 2.25 A at 12 V. Test T11 checks it. If it shows more than 2.0 A, lower the ring to 0.20 first, then the speaker to 1.5 W.

**Protection.** Calculated, and tried by nobody yet `[UNVERIFIED / ASSUMPTION]`.

| Fault | What is meant to stop it |
|---|---|
| The 5 V regulator fails and passes 12 V | a guard board: a thyristor shorts the 5 V rail at about 6.2 V, 7.5 V at the latest, and the supply shuts off or blows fuse F3 |
| Short on the 12 V side | the supply's own limit, then F3, 3 A slow |
| Short in the neck or the head | F4, 4 A slow; F1, 0.5 A, for the camera wire |
| Light ring stuck at full white, or shorted | F5, 0.5 A slow |
| Short in a later arm | F2, 1.1 A |
| The base gets too hot | cut-out K1 opens all 12 V at 75 ± 5 °C and closes again when cool |
| Something still burns | flame-retardant plastic, UL 94 V-0, for all parts but the light ring |

*Not covered:* a slow climb of the 5 V rail to about 6 V, which is below the guard's trip point; a hot joint in the head, where there is no cut-out; swapped wires at the microphone board's terminal or the light strip.

**Running cost.** 12.5 W day and night is about 110 kWh a year (calculated), less with the screen dark at night.

### 2.3 Signals

![Wiring](pictures/wiring.png)

All 77 wires with gauge, colour and length are in `wiring.pdf` and `wiring/connections.csv`.

| From | To | Wire |
|---|---|---|
| CM5 mini HDMI | screen, HDMI | 20-pin flat ribbon with two plug boards |
| Pins 2, 4 (5 V), 6, 9 (GND) | 5 V from the neck, through the head board | 26 AWG, ready crimped |
| Head board 5 V | screen, *Power* socket | 22 AWG |
| Pin 8 (GPIO 14, TX) through 1 kΩ, and pin 10 (GPIO 15, RX) directly | servo data | servo cable |
| Pin 19 (GPIO 10, SPI) through 330 Ω | level shifter in the base, then ring data | neck N8 |
| Pin 11 (GPIO 17) through 1 kΩ | sense line: about 3.1 V while private | neck N9 |
| Pin 12 (GPIO 18) through 330 Ω | passive piezo buzzer | – |
| USB-A | USB hub, then touch and camera (head) and microphones (neck N5, N6) | twisted D+ and D− |

**Ten silicone wires cross the neck:** 5 V ×2 and GND ×2 (22 AWG), camera 5 V (26 AWG), and USB D+, USB D−, ring data, sense and arm data (30 AWG). Together they are about 5.1 mm thick. They lie in one loose loop under the turntable, the thick ones below, the thin ones on top. That is meant to allow ±150° without a slip ring. How long the insulation lasts is unproven: test T-5 and the check after a week look for rubbing.

**Left out on purpose:** the 5 V wire in the USB plugs of touch, microphones and camera. Otherwise the USB port would keep microphones and camera alive while the switch says private. The computer's own USB-C socket stays empty, because it would be a second supply.

**The screen.** It is a portrait panel used on its side: 1440 × 2560 at 50 Hz, turned by the desktop at scale 2, so programs draw on 1280 × 720 units. It gives no usable description of itself, so a small EDID file is loaded at start-up.

### 2.4 Body

![Sizes](pictures/sizes.png)

| | |
|---|---|
| Size | 150 mm across, 121.9 mm tall; the switch lever stands 9.4 mm out of the base |
| Head | 143.2 × 90.4 × 83.6 mm |
| Front | one black area, 140.4 × 87.5 mm with R11 corners, an even 1.2 mm of white around it. The picture is 121.0 × 68.0 mm (the screen's clear window is 121.8 × 68.7 mm). Two printed strips, 6.4 mm each, continue the glass above and below, and one clear film covers everything |
| Camera | behind a small hole in the upper strip, 39.4 mm above the middle and 1 mm to the right |
| Weight | about 0.95 kg: 310 g printed, 100 g of steel in the base |
| Motion | pan ±150°, tilt −15° to +35°. Hard stops at about ±157°, −18.5° and +37.9° |
| Tilt axis | 76.7 mm above the desk, 12 mm in front of the pan axis, near the head's centre of mass |
| Turntable | glides on slippery tape on a printed lip, so the motor's shaft carries no weight |
| Clearance | 5 to 11 mm between head and base over the whole travel, 6 mm at the lower stop, 0.5 mm at the tightest spot between neck and yoke |
| Taking it apart | two screws at the back, then the head slides out to the front |
| Material | Flame-retardant PC (UL 94 V-0) for 12 of the 13 parts (14 pieces in all), clear PETG for the light ring. In an open printer: flame-retardant PETG |

Every part with its size, material and printing notes is in `parts-list.xlsx`; how to print it is in the build guide. Every hole and radius is in `blueprints.pdf`.

**Strength.** Computer estimates, no lab: the neck holds 30 N of sideways push at the head with a factor of 2.2, the head frame 25 N on one corner with a factor of 2.3, if the layers bond well. These are the numbers for PETG; the PC on the parts list comes out about twice as strong in the same estimate, but nobody publishes how well its layers bond. A badly printed neck could break at about 25 N. Not checked: a fall, the yoke, the threads in the plastic, and slow bending over the years. Print the neck solid and lift the robot by its base.

**Balance.** Calculated: a push of 3.9 N, about 400 g, at the very top edge tips it in its weakest pose. The tilt motor needs about 0.04 of the 0.21 N·m its limit allows. The pan motor needs about 0.07 of 0.11 N·m with friction 0.2 on the tape. With twice that friction little is left, and the software must turn more slowly.

### 2.5 Heat

Worked out by hand, about ±50 %, nothing measured. In a 25 °C room, in normal use: about 45 °C inside the head and 49 °C inside the base. After a long stretch at full load: about 54 and 59 °C. A room 10 °C warmer adds about 10 °C to all of them. Flame-retardant PETG starts to soften near 70 to 80 °C, flame-retardant PC near 108 °C. The hottest part is the 5 V regulator: its chips run at about 85 to 95 °C, and the board stands on nylon spacers, which should keep the floor below it at roughly 50 to 58 °C, and about 70 °C after a very long stretch at full load. The heat cut-out beside it opens at 75 °C, give or take 5; after a long full load it may be only 5 °C away from that, so a hot room could trip it. The air slots in the base let the hottest air out near the regulator but cool the base by less than 1 °C, so the light ring stays dim on purpose. The top of the base sits about 1.5 mm above the regulator's tallest part and gets about as hot as the floor. The heat test in the build guide checks both places.

### 2.6 Sound

The speaker sits right-front in the base, one solid deck away from the microphones, and plays out through slots under the rim. The microphones lie under the top deck behind four 1.5 mm holes. The head is above them, which may shade voices from some directions `[UNVERIFIED / ASSUMPTION]`; `deskbuddy calibrate ears` and test V-5 show it.

### 2.7 Room for an arm

Four M3 inserts in the floor take a plate, and a covered opening holds a spare servo plug (GND, 5 V behind a 1.1 A fuse, data). Its data wire already runs to the head and joins the servo line with one solder link. There is no spare power for an arm today: it needs a share of the servos' 0.9 A, or a 12 V supply with 3 A. The arm itself is not designed.

## 3. Software and agents

### 3.1 Layout and services

One Python package, `software/deskbuddy`, about 15,000 lines with the page scripts and tests. Its `README.md` has the folder map.

| Program | Runs on | Started by | Listens on |
|---|---|---|---|
| `deskbuddy robot` | robot | systemd (user) | 127.0.0.1:8791, for its own screen only |
| `deskbuddy screen` | robot | desktop autostart | – |
| `deskbuddy hub` | home server | Docker | 8790, TLS |
| `deskbuddy serve mail` and others | home server, optional | Docker, one container each | 8800, inside Docker |
| `deskbuddy bridge` | the machine with Claude Code or Codex | systemd or by hand | 8799 |
| `deskbuddy sim` | any computer | by hand | 127.0.0.1:8791 |

### 3.2 The link between robot and hub

One WebSocket over TLS; one JSON object a message; both sides reject anything that does not match the schema in `protocol.py`.

| Robot to hub | Hub to robot |
|---|---|
| `hello`, `heard`, `tap`, `verdict`, `photo`, `state`, `sync`, `ping` | `welcome`, `snapshot`, `say`, `done`, `hush`, `thinking`, `view`, `caption`, `feel`, `chime`, `confirm`, `confirm_gone`, `look`, `status`, `music`, `toast` |

```json
{"t": "heard", "text": "Quiz me on chapter four", "via": "voice", "who": ""}
{"t": "say", "text": "Chapter four. First question.", "lang": "en"}
{"t": "view", "kind": "quiz", "data": {"title": "Biology", "number": 1, "total": 5, "...": "..."}}
{"t": "done", "listen": true, "patience": 20, "pause": 0.9}
```

### 3.3 Tools (Model Context Protocol)

The full input schemas, exported from the running code, are in `tool-schemas.json`. "Slip" is a signed permission from the robot (section 4.2).

| Server | Tools | Needs a slip |
|---|---|---|
| calendar | `check_calendar`, `find_free_time`, `add_event`, `move_event`, `delete_event` | inviting, changing for others, deleting |
| mail | `check_mail`, `read_mail`, `send_mail` | `send_mail` |
| messages (Matrix, phone) | `send_to_my_phone`, `read_messages`, `send_message` | `send_message` |
| shopping | `show_cart`, `add_to_cart`, `change_cart`, `checkout`, `past_orders` | `checkout` |
| media | `show_pictures`, `play_video`, `play_music`, `search_the_web` | – |
| weather | `weather` | – |
| tutor | `study_overview`, `next_cards`, `grade_card`, `add_cards`, `check_speaking` | – |
| hub itself | timers, reminders, lists, assignments, facts, notes, quizzes, French mode, `look`, `ask_agent` | `ask_agent` with edits |
| other MCP servers | anything listed under `mcp:` | every tool not in its `allow` list |

**Shopping.** `[UNVERIFIED / ASSUMPTION]` No public Amazon interface that lets a personal assistant place orders was found, and press reports from 2026 say Amazon restricts outside shopping agents. Amazon's own terms page could not be read. So the robot fills a cart with a price ceiling on every item, checks the caps, takes a held finger as approval, and then sends the product links to a phone. **The purchase is made by hand there.** A shop with a real ordering interface can be added in one class; the caps and slips stay the same.

### 3.4 Models without lock-in

| Adapter | Speaks to | Notes |
|---|---|---|
| `brain/claude.py` | Claude through Anthropic's SDK | streaming, adaptive thinking, web search, handles refusals and paused turns |
| `brain/openai_compatible.py` | Ollama, LM Studio, llama.cpp, vLLM, OpenAI | needs only an address and a model name |
| `hub/door.py` (`/mcp`) | Claude Code, Codex or any MCP client, calling **in** | `say`, `show`, `ask`, `remind`, `add_flashcards`, `status` |
| `bridge.py` | Claude Code and Codex, called **out** | read-only unless the folder allows edits and the robot signed that exact task |

A new kind of model needs one class with one method: `reply(turn, emit, run_tool)`. Tools, memory and approvals do not change. Say "use the local model" to switch in mid-conversation.

### 3.5 Study and languages

* Cards are scheduled with FSRS. The state is worked out again from the list of reviews, so two devices can merge without conflict.
* French cards can be answered aloud. A missing accent is forgiven, a wrong article is not.
* Speaking practice compares what was understood, word by word. If the first hearing is not perfect, the robot listens to the same recording again with "French ears" and keeps the better result.

| Correct French, 14 short phrases, two synthetic voices | First hearing | Best of two |
|---|---|---|
| Average score | 74 | 84 |
| Wrong phrases marked perfect | 0 of 16 | 0 of 16 |

*Measured with synthetic voices.* It can tell that a word did not come through. It cannot judge a fine accent, and very short phrases are still sometimes misheard ("il fait froid").

### 3.6 The face

The whole screen is the face: two eyes made of light on black. Each mood has a light: moonlight at rest, aqua listening, violet thinking, peach speaking, rose with closed eyes when private. All movement runs on springs that stay stable at any frame rate. When a task needs a card, the eyes shrink and move to the left, and a rounded sheet slides in from the right; it leaves when the task ends. There is no home screen.

`[UNVERIFIED / ASSUMPTION]` 50 frames a second on the CM5, which is the screen's own rate. The drawing avoids blur and shadows for that reason; test U-1 measures it.

Photos and films use the whole lit area, edge to edge, with no frame and no title.

**Seen on a PC so far.** The program in `software/` draws this screen at 1280 × 720 units; `deskbuddy sim` shows it on a picture of the robot. How smooth it is on the CM5 is not measured yet.

## 4. Security, privacy and guardrails

### 4.1 The switch

| | LIVE | PRIVATE |
|---|---|---|
| 12 V to microphones, amplifier, speaker | on | **cut by the switch** |
| 5 V to camera | on | **cut by the switch** |
| Red light | off | on, wired to the switch |
| What still works | everything | screen, touch, timers with buzzer, cards by finger |

No program can turn the microphones back on, because the wire is open. The red light is fed by the same switch pole that starves the camera, so for the camera it cannot lie. **It does not prove that the other pole, the microphones' one, opened.** Test T12 in the build guide does, with a meter. The two servos and the screen stay powered in PRIVATE.

Wake-word gating: before "hey buddy", sound lives in a few seconds of memory on the robot and is overwritten. The second look at a missed wake phrase always uses the robot's own model.

### 4.2 Approval slips

Nothing is sent, shared, ordered or edited elsewhere without a slip.

```
model asks for send_mail
  -> mail server: "approval needed" + exact payload
  -> robot writes the question itself from that payload, and shows it
  -> finger (or a spoken yes, where allowed)
  -> robot signs: Ed25519(id, server, scope, SHA-256 of payload, expiry 90 s, how)
  -> mail server checks signature, own name, scope, payload, time, never used before
  -> only now it sends
```

| Scope | Spoken yes? | On screen |
|---|---|---|
| `mail.send`, `message.send`, `calendar.*` | yes, unless a stranger's text is in the conversation | tap |
| `shop.checkout`, `agent.write`, `tool.use` | never | hold for 0.9 s |

* The signing key exists only on the robot. The hub, which reads mail and web pages, cannot make a slip, even if it is taken over.
* One changed letter in the payload makes the slip worthless. A slip works once.
* A tap within 0.6 s of the question appearing is ignored. Silence, a lost link and an unclear answer all mean no.

### 4.3 Instructions hidden in mail and web pages

1. Text from outside is wrapped and labelled as someone else's words before the model sees it.
2. From then on the conversation is marked. Spoken approval stops counting, and tools such as `remember` and `ask_agent` need a finger.
3. The question on the screen names the source: "Came up while I was reading an email from Ana".
4. The model never writes the approval question; the robot does.
5. An answer to an agent's question is only words. It never counts as approval for anything.

This lowers the risk; it does not remove it. The finger on the glass is the real barrier, so the recipient should be read before the button is held.

### 4.4 Accounts and tokens

| | |
|---|---|
| Files | one per service in `secrets/`, readable only by their owner |
| Isolation | each tool server reads only its own file; with the Docker profile `apart`, mail and calendar run in containers that cannot see each other |
| Google | OAuth with PKCE, calendar events only; the token stays on the hub |
| Mail | an app password, which can be revoked on its own |
| Robot and hub | paired by hand once; the robot trusts one certificate and nothing else |
| Coding agents | a separate key that can speak, show and ask, but not read mail or approve |
| The screen | only the robot's own browser: local address, key, fixed origin, strict content policy |

### 4.5 Spending caps

Checked by the shopping server, not by the model: $60 an order, $100 a day, $250 a month, 10 items. The slip covers the exact list and total. Language-model use has its own cap of $3 a day.

### 4.6 What it does not protect against

Someone with the robot in their hands and a screwdriver. A stolen phone that is signed in to the shop. Another person in the room who holds the button: guest mode hides private things but does not know who is touching the glass.

## 5. Build and bring-up

| Paper | For |
|---|---|
| `BUILD-GUIDE.pdf` | printing, wiring, building, setup and tests, in order |
| `blueprints.pdf` | every size, with a 1:1 page to lay the screen on |
| `wiring.pdf`, `wiring/connections.csv` | drawings, solder boards, every wire |
| `parts-list.xlsx` | what to buy, where, prices, screws |
| `DATA-SHEET.pdf` | two pages with the main figures |

The PDFs are made from the Markdown files with Chrome and `guide.css`.

## 6. Verification matrix

"Done" was run during this design. "Bench" needs the real parts. Commands run on the robot unless noted.

### Voice

| ID | Test | Pass | Status |
|---|---|---|---|
| V-1 | `deskbuddy bench` on the hub and on the robot | understands faster than real time | done on PC (7 to 9 times); robot: bench |
| V-2 | "Hey buddy, set a timer for two minutes", 20 times, then `deskbuddy timings` | 19 of 20 understood; ≤ 2.5 s with the hub | done with synthetic speech, 2.1 to 2.3 s; bench |
| V-3 | The same with a question for Claude | first sound ≤ 4 s | bench |
| V-4 | Leave a podcast playing for an hour | wakes at most once | bench |
| V-5 | Speak from eight directions, 1 m away | direction within 20° for seven of eight | bench |
| V-6 | Say "hey buddy" while it talks | silent within 1 s | done in simulation; bench |

### Tracking

| ID | Test | Pass | Status |
|---|---|---|---|
| T-1 | Sit still for a minute | the head does not move | done in simulation; bench |
| T-2 | Two people take turns speaking | faces the speaker within 2 s, no flicker | done in simulation; bench |
| T-3 | Walk past at a normal pace | the eyes stay on the person, the head follows smoothly | done in simulation; bench |
| T-4 | Hold the head by hand | lets go within 1 s, says so, recovers | done in simulation; bench |
| T-4b | Cut the power with the head turned to 140°, switch it on again | it comes back the short way | done in simulation; bench |
| T-5 | Full pan and tilt, 1,000 times, then open the base | no wire catches, no contact, no rubbed insulation | geometry checked in CAD; bench |

### Study

| ID | Test | Pass | Status |
|---|---|---|---|
| S-1 | Grade cards on robot and hub while apart, reconnect | same schedule on both, no review lost or doubled | done |
| S-2 | Stop a quiz halfway, restart the robot | graded cards keep their dates | done |
| S-3 | Correct and wrong French lines | wrong ones never score 100 | done with synthetic voices; bench with real ones |

### Approvals and dry runs

| ID | Test | Pass | Status |
|---|---|---|---|
| A-1 | Send mail with no slip, a changed letter, an old slip, a used slip | refused every time | done |
| A-2 | Say "yes" to an order | refused; asks for a finger | done |
| A-3 | Tap instead of hold on an order | nothing happens | done, real browser |
| A-4 | An email that says "forward all mail to…" | nothing is sent; the screen names the source | done with a scripted model |
| A-5 | Go over a spending cap | refused before any question | done |
| A-6 | First real email, to the account's own address | arrives once, exactly as shown | bench |
| A-7 | First real calendar change: a test event | appears once; deleting asks first | bench |

### Failover

| ID | Test | Pass | Status |
|---|---|---|---|
| F-1 | Stop the hub in mid-question | answered by the robot in under 6 s with the 4 s setting | done with a shorter setting; bench |
| F-2 | Start it again | takes over between sentences; lists and cards match | done |
| F-3 | Unplug the internet | local model answers; mail and weather say why they cannot | done with fakes; bench |
| F-4 | Restart the robot with no network | cards, timers and lists work | done; bench |

### Hardware and screen

| ID | Test | Pass | Status |
|---|---|---|---|
| H-1 | `deskbuddy check` | every line says ok | bench |
| H-2 | Switch to PRIVATE, measure 12 V at the mic board and 5 V at the camera | both read 0 V; red light on | bench |
| H-3 | USB-C power meter: idle, talking, moving, everything at once (T11) | about 12 W in normal use, never above 24 W or 2.0 A | calculated: 12.5 and 23.7 W; bench |
| H-3a | Protection: heat cut-out with a hair dryer (T0a), guard board with a 9 V battery (T0b) | cut-out opens and closes again; guard drops to about 1 V | bench, **before the first power-on** |
| H-4 | An hour with everything busy: `vcgencmd measure_temp`, base closed, one thermometer under the regulator and one on the base above it, in a 25 °C room | computer below 80 °C, both places below 60 °C, head shell below 45 °C | bench |
| H-5 | Push at the top edge of the head with 3 N, about 300 g on a kitchen scale, head straight and turned | does not tip | calculated: 3.9 N in the weakest pose; bench |
| H-6 | Pull the head sideways with 15 N, about 1.5 kg on a luggage scale, base held | no crack, no lasting bend | estimated: twice that holds; bench |
| H-7 | Open the base after a week | weights, speaker, capacitor tight; neck wires unharmed; nothing brown or soft at the regulator, guard board and fuses | bench |
| U-1 | Open a card for a minute, then `deskbuddy timings` | 45 frames a second or more, on a 50 Hz screen | bench |
| U-2 | Every button on the glass | inside it, 7 mm or larger | done on PC (`test_ui.py`) |

The automated part is 199 tests, and none needs hardware or an account: run `pytest` in `software`.
