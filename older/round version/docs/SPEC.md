# Desk Buddy: engineering specification

A round robot, 6 inches tall, that sits on a desk, looks at whoever is talking, helps with school and French, and runs errands that you approve with a finger. The step-by-step build is in `BUILD-GUIDE.md`.

**How to read the labels.** *Measured* means it was run during this design, on a Windows PC, with the real software. *Vendor* means it was read on the maker's page on 26 December 2026. `[UNVERIFIED / ASSUMPTION]` means nobody has checked it yet; each one has a test in section 6. No physical robot has been built from these files yet.

## Assumptions & Knobs

You left these open, so the design uses the default. Every one can be changed without redesigning the rest.

| Input | Default used here | How to change it |
|---|---|---|
| Budget | About $460 in parts before shipping and tax, a third of it estimated; about $420 without camera and glow ring | `parts-list.xlsx` marks what can be left out |
| Printer | Any FDM printer with a 150 × 150 mm bed | parts are separate STL and STEP files |
| Robot computer | Raspberry Pi Compute Module 5 Lite, 4 GB, wireless | 2 GB is too small for the robot's own speech models |
| Robot OS | Raspberry Pi OS 64-bit, Debian 13, with desktop | the installer refuses anything else |
| Display | 3.4 inch round touch IPS, 800 × 800 | layout scales with the glass; the shell does not |
| Hub | One Docker container, 5 GB memory limit, on Proxmox or any PC | leave `hub.url` empty and the robot runs everything itself |
| Local GPU | Radeon RX 6800 XT, 16 GB, for a local language model | any OpenAI-compatible server in `brain.others` |
| Default language model | `claude-opus-5-6`, $3 a day at most, then the local model | `brain.default`, `brain.fallbacks`, `daily_budget_usd` |
| Wake phrase | "hey buddy" | `speech.wake_phrases` |
| Spending caps | $60 an order, $100 a day, $250 a month | `servers.shopping` |
| Spoken approval | Allowed for letters and invitations, never for money or code | `robot.voice_may_approve: false` turns it off everywhere |
| Quiet hours | 22:30 to 07:30 | `quiet` |

**Muse-style hardware.** `[UNVERIFIED / ASSUMPTION]` No public pinout or SDK for a Muse charm was found, so nothing here depends on one. Only the general idea is borrowed: a small, open, always-on companion with a face.

## 1. System architecture and dataflow

### 1.1 Who does what

```
   ROBOT (edge)                     HUB (homelab)                    CLOUD (optional)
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
                              and Codex       in folders you list
```

| | Robot | Hub | Cloud |
|---|---|---|---|
| Sound | always; discarded unless it woke up | only a finished sentence, for transcription | never |
| Camera | faces are tracked on board | only a photo you asked for | only that photo, if the model in use is a cloud one |
| Text | yes | yes | the conversation, if the model is a cloud one |
| Passwords and tokens | its signing key and the link key | one file per service | none |
| Works without the others | yes | yes | – |

### 1.2 Voice pipeline

```
mic ring -> XVF3800 (echo removed, beam) -> 100 ms blocks
  -> wake word (always on, about 3 MB model) --miss--> second look by the robot's own recogniser
  -> VAD: 0.9 s of silence ends your turn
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
| **You stop talking → first sound, no language model** | **2.1 to 2.3 s** | measured, PC processor |
| Same, with Claude | add its time to a first sentence | not measured: no API key was used |
| Same, on the robot's own processor | – | `[UNVERIFIED / ASSUMPTION]` run `deskbuddy bench` |

The microphone board removes the robot's own voice, so you can interrupt it by saying "hey buddy". In the test it fell silent about 0.7 s after the phrase ended.

### 1.3 Tracking loop

```
camera 12 fps -> YuNet face finder -> room angle ----+
mic ring 10 Hz -> direction of a voice --------------+-> who is speaking? -> eyes move first
                                                          |                    (screen, 25 Hz)
                                                          +-> head follows if more than 7 deg off
                                                              50 Hz, limits on speed and jerk
```

* Everything is kept in room angles, so people stay put while the head turns. The microphones sit in the base and never turn.
* A voice nobody can be seen for turns the head toward the sound; the camera then takes over.
* It changes person only when the reason lasts, and ignores moves smaller than 7°, so it never dithers.
* The camera is 10 to 100 ms late, so each picture is matched with where the head was when it was taken.

| Simulated room, 8 runs, 24 turns | Result |
|---|---|
| Turn to a voice it can't see | median 1.44 s, worst 1.68 s |
| Movement while someone sits still | 0.00° |
| Worst overshoot | 2.4° |
| Behind a person walking at 25° a second | median 11° (the eyes cover it) |

The face finder was also run on one real portrait photo: it found the face down to 18 pixels wide, and in a picture darkened to 15 %.

*The table was measured in simulation only.* The real servo, lens and room are tested in section 6.

### 1.4 Memory and search

| Layer | Where | Lives |
|---|---|---|
| Conversation | memory of the hub | until 20 quiet minutes have passed |
| Facts ("remember that…") | SQLite `facts` | until you say forget |
| Notes and class files (`.md`, `.txt`, `.pdf`) | SQLite `pieces`: 900 characters, 150 overlap | while the file is in the folder |
| Cards and every review | SQLite `cards`, `reviews` | always; copied to the robot |

Search joins exact words (SQLite FTS5) with meaning (vectors from any `/v1/embeddings` server in the house). Without that server, words alone still work.

### 1.5 Losing the hub or the internet

| What is missing | What happens |
|---|---|
| Internet | the router moves to a model marked `local: true`; mail, calendar and weather say they can't be reached |
| Hub | after 4 s of silence the robot's own small hub takes over: cards, quizzes, timers, lists, reminders. An unanswered question is asked again |
| Hub is back | the robot finishes the sentence or exercise it is in, then merges. Every row has its own ID, so nothing is counted twice |
| Hub and local model | rules, cards and timers still work; anything else gets a plain "I can't reach a language model" |
| A part of the robot | the rest starts without it, and `deskbuddy check` names it |

## 2. Hardware

### 2.1 Main parts

Prices and sizes: *vendor*, read 26 December 2026. The full list with links is in `parts-list.xlsx`.

| Job | Part | Why this one |
|---|---|---|
| Computer | Raspberry Pi CM5 Lite 4 GB (CM5104000) on Waveshare CM5-NANO-A, with the CM5 cooler | 55 × 40 mm; a normal Pi 5 does not fit beside the tilt servo |
| Display | Waveshare 3.4-DSI-TOUCH-C, 800 × 800 IPS, Ø115 mm | round, touch, glass to the edge |
| Microphones, echo removal, amplifier | Seeed reSpeaker Flex XVF3800, circular 4-mic | reports the direction of a voice; ring and board are separate |
| Speaker | Same Sky CES-40277-44-L200, 4 Ω, 4 W | has its own sealed chamber and a side port |
| Camera | OV5640 autofocus on a Seeed XIAO ESP32-S3 Sense, as a USB webcam | camera head is 8.5 mm wide, so it hides above the glass |
| Pan and tilt | 2 × ROBOTIS XL330-M288-T | serial bus, reports position, current and temperature |
| 12 V in | Adafruit HUSB238 USB-C board, from a Raspberry Pi 27 W supply | one ordinary cable |
| 5 V | Pololu D24V50F5, 5 A | servos and computer from one rail |
| Glow ring | WS2812B strip, 2.7 mm wide, 160 a metre, 56 lights | fits behind a 3 mm line of light |
| Privacy switch | MTS-202 two-pole toggle | cuts power itself; no software involved |
| USB hub | Adafruit CH334F, 4 ports | joins microphones and camera to one port |
| LED level shifter | SN74AHCT125N | 3.3 V to 5 V data |

`[UNVERIFIED / ASSUMPTION]` to settle on the bench before printing the shell:

1. The display runs on the CM5-NANO-A. Waveshare lists Pi 5 and CM5 for the display, and a 22-pin DSI port on the board, but not the pair together.
2. The board's hole positions and the height of parts on the microphone board were read from pictures.
3. The camera's field of view is not published. `deskbuddy calibrate eyes` measures it.
4. Espressif's USB webcam example runs on the XIAO with the pin table in the guide. The example does not name this board.
5. The one-resistor servo connection. It is a common shortcut, not ROBOTIS's own circuit. The fallback is a U2D2 USB adapter.

### 2.2 Power

```
Raspberry Pi 27 W USB-C supply
   |  asks for 12 V (up to 2.25 A)
[HUSB238]---12 V---+---------------------------------------------+
                   |                                             |
             [toggle, pole 1]                              [Pololu 5 V, 5 A]
                   |                                             |
          reSpeaker core board                  5 V bus in the base -------- glow ring, level shifter
          mics + amp + speaker                       |          |
          (dead in PRIVATE)                          |    [toggle, pole 2]
                                                     |      LIVE    -> camera 5 V
                                                     |      PRIVATE -> red light + sense line
                              through the neck: 2 x 5 V, 2 x GND
                                                     |
                              CM5 board, display, USB hub, pan servo, tilt servo
```

| Load | Most it takes | Basis |
|---|---|---|
| CM5 at 1.8 GHz, with cooler | 8 W | estimate |
| Display | 2.5 W | estimate |
| Both servos at their current limits (450 + 700 mA) | 5.8 W | setting, 5 V |
| Glow ring at 35 % | 2.5 W | estimate |
| Camera and hub | 1 W | estimate |
| 5 V rail together | 19.8 W, 4.0 A of 5 A | sum |
| Taken from 12 V at 90 % | 22 W | |
| Microphones and speaker, loud | 4 W | speaker rating |
| **Total** | **26 W of 27 W** | everything at its limit at once |

Normal use should be near 10 W. Check it with a USB-C power meter (test H-3). The firmware limits servo current and ring brightness, so the total can't creep up.

### 2.3 Signals

| From | To | Wire |
|---|---|---|
| CM5 board DSI port | display | 22-pin flat cable, supplied |
| Pins 2, 4 (5 V), 6, 9 (GND) | 5 V from the neck, and on to display power | 24 AWG |
| Pin 8 (GPIO 14, TX) through 1 kΩ, and pin 10 (GPIO 15, RX) directly | servo data | servo cable |
| Pin 19 (GPIO 10, SPI) | level shifter in the base, then ring data | neck |
| Pin 11 (GPIO 17) | sense line: 3.2 V while private | neck |
| Pin 12 (GPIO 18) | small buzzer | – |
| USB-A | USB hub, then camera (head) and microphones (neck) | twisted D+ and D− |

```mermaid
flowchart LR
  subgraph BASE
    PSU["USB-C supply<br/>27 W"] -->|"12 V"| PD["HUSB238"]
    PD -->|"12 V"| S1{{"Switch, side 1"}}
    S1 -->|"12 V while LIVE"| MIC["Microphone board"]
    RING["Microphone ring"] ---|"24-pin flat"| MIC
    MIC --> SPK["Speaker 4 ohm"]
    PD -->|"12 V"| REG["5 V regulator, 5 A"]
    REG --> S2{{"Switch, side 2"}}
    S2 -->|"5 V while PRIVATE"| RED["Red light + divider"]
    REG --> LS["Level shifter"] --> GLOW["Glow ring, 56 lights"]
  end
  subgraph HEAD
    CM5["CM5 on CM5-NANO-A"]
    DSI["Round touch screen"]
    HUB["USB hub"]
    CAM["XIAO + OV5640"]
    TILT["Tilt servo, ID 2"] --- PAN["Pan servo, ID 1"]
    BUZ["Buzzer"]
  end
  REG ==>|"5 V x2, GND x2"| CM5
  S2 -->|"camera 5 V while LIVE"| CAM
  RED -->|"sense, GPIO 17"| CM5
  CM5 -->|"SPI, GPIO 10"| LS
  CM5 ---|"DSI, 22-pin"| DSI
  CM5 ---|"UART, GPIO 14 + 15"| TILT
  CM5 -->|"GPIO 18"| BUZ
  CM5 ---|"USB-A"| HUB
  HUB ---|"USB, no 5 V"| CAM
  HUB ---|"USB, no 5 V"| MIC
```

The same picture, drawn, is `pictures/wiring.svg`.

Nine soft silicone wires cross the neck: 5 V ×2, GND ×2, USB D+, USB D−, camera 5 V, ring data, sense. They make one rolling loop under the turntable, so ±150° needs no slip ring.

Two wires are **left out on purpose**. The microphone board's and the camera's USB cables carry no 5 V. Otherwise the USB port would keep them alive while the switch says private.

### 2.4 Body

| | |
|---|---|
| Size | 128 mm wide, 152 mm tall (6.0 in) |
| Motion | pan ±150°, tilt −15° to +35°; a tab in the turntable stops the pan at about 157°, so turning the head by hand cannot wind up the wires. After a power cut the software works out which turn the servo is on before it moves |
| Face | the screen's glass is round and flush with a black plate that carries the outline out to the shell. One piece of glossy black film (`enclosure/face-film.dxf`) covers plate and glass edge, so the face looks like one black disc. The lit circle in it is 87.6 mm wide. With only the eyes showing you can't see where it ends; with a card open you see a black rim about 20 mm wide around the picture |
| Tilt axis | 83.5 mm above the desk, 12 mm in front of the pan axis, close to the head's centre of mass |
| Turntable | runs on a printed lip with PTFE tape, so the servo shaft carries no weight |
| Balance | 70 g of steel weights in the base, about 740 g in all. Calculated: it starts to tip at a sideways push of 1.9 N at the very top, or 2.8 N at 100 mm. A tap is lighter than that; a firm poke is not (test H-5) |
| Clearance | head to base never closer than 1.8 mm, checked over the whole range of pan and tilt in the model |
| Cooling | vent slots behind the cooler; processor capped at 1.8 GHz `[UNVERIFIED / ASSUMPTION]` until test H-4 |
| Material | PETG for every part |

Every part, its size and its printing notes are in the build guide.

### 2.5 Sound

The speaker sits right-front in the base, 100 mm and one solid deck away from the microphones, and plays out through slots under the rim. The microphones lie under the top deck with a foam gasket and four 1.5 mm holes. The head is above them, which may shade voices from some directions `[UNVERIFIED / ASSUMPTION]`; `deskbuddy calibrate ears` and test V-5 show it.

## 3. Software and agents

### 3.1 Layout and services

One Python package, `software/deskbuddy`, about 15,000 lines with the page scripts and tests. Its `README.md` has the folder map.

| Program | Runs on | Started by | Listens on |
|---|---|---|---|
| `deskbuddy robot` | robot | systemd (user) | 127.0.0.1:8791, for its own screen only |
| `deskbuddy screen` | robot | desktop autostart | – |
| `deskbuddy hub` | homelab | Docker | 8790, TLS |
| `deskbuddy serve mail` and others | homelab, optional | Docker, one container each | 8800, inside Docker |
| `deskbuddy bridge` | the machine with Claude Code or Codex | systemd or by hand | 8799 |
| `deskbuddy sim` | any computer | you | 127.0.0.1:8791 |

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
| your own MCP servers | anything you list under `mcp:` | every tool not in its `allow` list |

**Shopping.** `[UNVERIFIED / ASSUMPTION]` No public Amazon interface that lets a personal assistant place orders was found, and press reports from 2026 say Amazon restricts outside shopping agents. Amazon's own terms page could not be read. So the robot fills a cart with a price ceiling on every item, checks the caps, takes a held finger as approval, and then sends the product links to your phone. **You press Buy.** A shop with a real ordering interface can be added in one class; the caps and slips stay the same.

### 3.4 Models without lock-in

| Adapter | Speaks to | Notes |
|---|---|---|
| `brain/claude.py` | Claude through Anthropic's SDK | streaming, adaptive thinking, web search, handles refusals and paused turns |
| `brain/openai_compatible.py` | Ollama, LM Studio, llama.cpp, vLLM, OpenAI | needs only an address and a model name |
| `hub/door.py` (`/mcp`) | Claude Code, Codex or any MCP client, calling **in** | `say`, `show`, `ask`, `remind`, `add_flashcards`, `status` |
| `bridge.py` | Claude Code and Codex, called **out** | read-only unless the folder allows edits and the robot signed that exact task |

A new kind of model needs one class with one method: `reply(turn, emit, run_tool)`. Tools, memory and approvals don't change. Say "use the local model" to switch in mid-conversation.

### 3.5 Study and French

* Cards are scheduled with FSRS. The state is worked out again from the list of reviews, so two devices can merge without conflict.
* French cards can be answered aloud. A missing accent is forgiven, a wrong article is not.
* Speaking practice compares what was understood, word by word. If the first hearing isn't perfect, the robot listens to the same recording again with "French ears" and keeps the better result.

| Correct French, 14 short phrases, two synthetic voices | First hearing | Best of two |
|---|---|---|
| Average score | 74 | 84 |
| Wrong phrases marked perfect | 0 of 16 | 0 of 16 |

*Measured with synthetic voices.* It can tell you a word didn't come through. It can't judge a fine accent, and very short phrases are still sometimes misheard ("il fait froid").

### 3.6 The face

The whole screen is the face: two eyes made of light on black. Each mood has a light: moonlight at rest, aqua listening, violet thinking, peach speaking, rose with closed eyes when private. All movement runs on springs that stay stable at any frame rate. When a task needs a card, the eyes shrink to the top and a rounded sheet rises below them; it leaves when the task ends. There is no home screen.

`[UNVERIFIED / ASSUMPTION]` 60 frames a second on the CM5. The drawing avoids blur and shadows for that reason; test U-1 measures it.

## 4. Security, privacy and guardrails

### 4.1 The switch

| | LIVE | PRIVATE |
|---|---|---|
| 12 V to microphones, amplifier, speaker | on | **cut by the switch** |
| 5 V to camera | on | **cut by the switch** |
| Red light | off | on, wired to the switch |
| What still works | everything | screen, touch, timers with buzzer, cards by finger |

No program can turn the microphones back on, because the wire is open. The red light can't lie, because the same switch pole that feeds it is the one that starved the camera.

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

* The signing key exists only on the robot. The hub, which reads mail and web pages, can't make a slip, even if it is taken over.
* One changed letter in the payload makes the slip worthless. A slip works once.
* A tap within 0.6 s of the question appearing is ignored. Silence, a lost link and an unclear answer all mean no.

### 4.3 Instructions hidden in mail and web pages

1. Text from outside is wrapped and labelled as someone else's words before the model sees it.
2. From then on the conversation is marked. Spoken approval stops counting, and tools such as `remember` and `ask_agent` need a finger.
3. The question on the screen names the source: "Came up while I was reading an email from Ana".
4. The model never writes the approval question; the robot does.
5. An answer to an agent's question is only words. It never counts as approval for anything.

This lowers the risk; it doesn't remove it. The finger on the glass is the real barrier, so read the recipient before you hold.

### 4.4 Accounts and tokens

| | |
|---|---|
| Files | one per service in `secrets/`, readable only by you |
| Isolation | each tool server reads only its own file; with the Docker profile `apart`, mail and calendar run in containers that can't see each other |
| Google | OAuth with PKCE, calendar events only; the token stays on the hub |
| Mail | an app password, which you can revoke alone |
| Robot and hub | paired by hand once; the robot trusts one certificate and nothing else |
| Coding agents | a separate key that can speak, show and ask, but not read mail or approve |
| The screen | only the robot's own browser: local address, key, fixed origin, strict content policy |

### 4.5 Spending caps

Checked by the shopping server, not by the model: $60 an order, $100 a day, $250 a month, 10 items. The slip covers the exact list and total. Language-model use has its own cap of $3 a day.

### 4.6 What it does not protect against

Someone with the robot in their hands and a screwdriver. A stolen phone that is signed in to your shop. A person in the room who holds the button for you: guest mode hides private things but does not know who is touching the glass.

## 5. Build and bring-up

See `BUILD-GUIDE.md` and the ready-made `BUILD-GUIDE.pdf`. To make the PDF yourself, on Linux or macOS from this folder:

```sh
pandoc BUILD-GUIDE.md --from gfm --to html5 --standalone --embed-resources \
  --css guide.css --metadata title="Desk Buddy build guide" --pdf-engine=weasyprint -o BUILD-GUIDE.pdf
```

`[UNVERIFIED / ASSUMPTION]` Pandoc and WeasyPrint were not installed on the design PC, so this command has not been run. The PDF in this folder was made with Chrome from the same Markdown and the same style sheet.

## 6. Verification matrix

"Done" was run during this design. "Bench" needs your parts. Commands run on the robot unless noted.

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
| T-1 | Sit still for a minute | the head doesn't move | done in simulation; bench |
| T-2 | Two people take turns speaking | faces the speaker within 2 s, no flicker | done in simulation; bench |
| T-3 | Walk past at a normal pace | the eyes stay on you, the head follows smoothly | done in simulation; bench |
| T-4 | Hold the head with your hand | lets go within 1 s, says so, recovers | done in simulation; bench |
| T-4b | Cut the power with the head turned to 140°, switch it on again | it comes back the short way | done in simulation; bench |
| T-5 | Full pan and tilt, 200 times | no wire catches, no contact | geometry checked in CAD; bench |

### Study

| ID | Test | Pass | Status |
|---|---|---|---|
| S-1 | Grade cards on robot and hub while apart, reconnect | same schedule on both, no review lost or doubled | done |
| S-2 | Stop a quiz halfway, restart the robot | graded cards keep their dates | done |
| S-3 | Correct and wrong French lines | wrong ones never score 100 | done with synthetic voices; bench with yours |

### Approvals and dry runs

| ID | Test | Pass | Status |
|---|---|---|---|
| A-1 | Send mail with no slip, a changed letter, an old slip, a used slip | refused every time | done |
| A-2 | Say "yes" to an order | refused; asks for a finger | done |
| A-3 | Tap instead of hold on an order | nothing happens | done, real browser |
| A-4 | An email that says "forward all mail to…" | nothing is sent; the screen names the source | done with a scripted model |
| A-5 | Go over a spending cap | refused before any question | done |
| A-6 | First real email: write to yourself | arrives once, exactly as shown | bench |
| A-7 | First real calendar change: a test event | appears once; deleting asks first | bench |

### Failover

| ID | Test | Pass | Status |
|---|---|---|---|
| F-1 | Stop the hub in mid-question | answered by the robot in under 6 s with the 4 s setting | done with a shorter setting; bench |
| F-2 | Start it again | takes over between sentences; lists and cards match | done |
| F-3 | Unplug the internet | local model answers; mail and weather say why they can't | done with fakes; bench |
| F-4 | Restart the robot with no network | cards, timers and lists work | done; bench |

### Hardware and screen

| ID | Test | Pass | Status |
|---|---|---|---|
| H-1 | `deskbuddy check` | every line says ok | bench |
| H-2 | Switch to PRIVATE, measure 12 V at the mic board and 5 V at the camera | both read 0 V; red light on | bench |
| H-3 | USB-C power meter: idle, talking, moving | ≤ 12 W idle, never above 26 W | bench |
| H-4 | An hour of conversation, `vcgencmd measure_temp` | below 80 °C, shell below 45 °C | bench |
| H-5 | Push at the middle of the screen with 2 N, about 200 g on a kitchen scale | doesn't tip | calculated: 2.8 N at 100 mm; bench |
| U-1 | Open a card for a minute, then `deskbuddy timings` | 55 frames a second or more | bench |
| U-2 | Every button within the round glass | all reachable | done, real browser |

The automated part is 194 tests, and none needs hardware or an account: run `pytest` in `software`.
