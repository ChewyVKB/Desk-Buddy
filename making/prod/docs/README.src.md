<div align="center">

![Desk Buddy on a desk, looking at you](docs/pictures/desk.jpg)

# Desk Buddy

**A desk robot with a wide touch screen for a face. It turns to whoever is talking.**

[**Try it in your browser**](https://chewyvkb.github.io/Desk-Buddy/simulator/) · [Website](https://chewyvkb.github.io/Desk-Buddy/) · [Build guide](docs/BUILD-GUIDE.pdf) · [Parts list](docs/parts-list.xlsx) · [Blueprints](docs/blueprints.pdf)

</div>

> [!NOTE]
> **Nobody has built one yet.** The design is finished on the computer and every picture here is computer-made. [What that means](#where-it-stands)

## It looks at you

It hears where a voice comes from, sees faces, and turns and nods to follow the conversation: 150° to each side, 35° up, 15° down.

![The robot turning between two people as they talk](docs/pictures/follows.webp)

## What it does

| | | |
|---|---|---|
| ![Talking in French](docs/pictures/french.jpg) | ![A biology quiz](docs/pictures/quiz.jpg) | ![Help with maths](docs/pictures/maths.jpg) |
| **Speaks French with you**, and corrects you kindly | **Quizzes you** and runs your flashcards | **Helps with homework**, one step at a time |
| ![A photo over the whole screen](docs/pictures/photo.jpg) | ![A study video at night](docs/pictures/night.jpg) | ![The back of the robot](docs/pictures/back.jpg) |
| **Shows photos and videos** as large as the screen | **Dims at night**, with a ring of light in the base | **Looks tidy from behind**, with one cable |

It also handles your calendar, mail, shopping lists, timers and music, and keeps an eye on a home server.

![Nine things on its screen: a flashcard, a quiz, maths, a photo, a video, the calendar, a timer, music and the weather](docs/pictures/screens.webp)

**You stay in charge.** Nothing is sent or bought without your finger or your voice. One switch on the base cuts the power to its microphones and camera.

## Look inside

{{W}} mm wide, {{H}} mm tall, printed at home, with a Raspberry Pi computer in its head.

| | |
|---|---|
| ![Every part of the robot, pulled apart, with its name](docs/pictures/exploded.jpg) | ![The open base from above, with the name of each part](docs/pictures/inside-base.jpg) |

## Build your own

| Open this | For |
|---|---|
| [docs/BUILD-GUIDE.pdf](docs/BUILD-GUIDE.pdf) | **Start here.** Every step from printing to the first "Hey buddy", with a test after each part |
| [docs/parts-list.xlsx](docs/parts-list.xlsx) | What to buy, with links and prices, sorted by shop; every printed part and every screw |
| [docs/blueprints.pdf](docs/blueprints.pdf) | Drawings with measurements of the whole robot and of each printed part |
| [docs/wiring.pdf](docs/wiring.pdf) | Wiring, power, the three solder boards hole by hole, and all {{WIRES}} wires |
| [docs/DATA-SHEET.pdf](docs/DATA-SHEET.pdf) | The robot on two pages |
| [docs/SPEC.pdf](docs/SPEC.pdf) | The full technical specification, also as [text](docs/SPEC.md) |
| [enclosure/print/](enclosure/print/) | The files for the printer, already turned the right way up |
| [enclosure/desk_buddy.step](enclosure/desk_buddy.step) | The whole robot for CAD programs |
| [enclosure/front-film.dxf](enclosure/front-film.dxf) | The outline of the clear front film |

You need a 3D printer with a {{BED}} mm bed that can print flame-retardant plastic (a closed one is best), a soldering iron, a multimeter, and about ${{COST}} for parts before shipping and tax.

## The software

| Folder | What is in it |
|---|---|
| [software/](software/) | The robot, the hub for a home server, and their tests |
| [simulator/](simulator/) | A page that plays through everything the screen does, with made-up mail, people and shops. Its voice is computer-made, with Supertonic 3 |

**Try it first.** Three ways, from quick to real:

| Open this | What you get |
|---|---|
| [The simulator](https://chewyvkb.github.io/Desk-Buddy/simulator/) | A tour in your browser, nothing to install. Its answers are prepared, so it shows how the robot behaves, not how clever it is. Without internet, open [simulator/index.html](simulator/index.html) |
| `Start Desk Buddy.cmd` | The robot's real program with a drawn body, on a Windows PC. Type to it, press buttons, watch it follow people. The first start sets it up and needs the internet; it asks before it installs Python |
| `Start Desk Buddy with voice.cmd` | The same, but you talk to it through the PC's microphone and speakers |

Flashcards, timers and lists work without any account. For real conversation it needs a language model: see [software/README.md](software/README.md). On a Mac or Linux, the same file says what to type.

## Where it stands

As of {{DATE}}:

* The body, the wiring and the papers are finished **on the computer**. Nobody has built one yet.
* Sizes of bought parts come from their makers' pages. Where a maker gives none, the guide says so and tells you what to measure first.
* Strength, heat, balance and power are calculated, not measured. No engineer has checked them. **Have someone qualified look at it before you use it**, and keep it away from small children.
* **Protection is designed in, but untested:** fuses, a guard against too much voltage, a heat cut-out, and flame-retardant plastic. Don't leave the robot running alone or overnight until every test in the build guide has passed on your own robot.
* The robot's software passes {{TESTS}} automatic tests on a PC. It has not run on the robot's own computer yet.

The earlier round version is in [older/](older/), and the drafts that led here are in [sketches/](sketches/). Where the project stands and what comes next is in [STATUS.md](STATUS.md); the scripts that make the drawings and papers are in [making/](making/).
