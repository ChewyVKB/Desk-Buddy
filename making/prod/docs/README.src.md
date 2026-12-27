<div align="center">

![Desk Buddy on a desk, looking up](docs/pictures/desk.jpg)

# Desk Buddy

**An open desk robot with a wide touch screen for a face. It turns to whoever is talking.**

[**Try it in the browser**](https://chewyvkb.github.io/Desk-Buddy/simulator/) · [Website](https://chewyvkb.github.io/Desk-Buddy/) · [Build guide](docs/BUILD-GUIDE.pdf) · [Parts list](docs/parts-list.xlsx) · [Blueprints](docs/blueprints.pdf)

</div>

> [!NOTE]
> **No robot has been built yet.** The design is finished on the computer, and every picture here is computer-made. [Details](#project-status)

Desk Buddy is a voice assistant with a body: a touch screen on a motorised neck, a Raspberry Pi computer, and a case from a home 3D printer. This repository holds everything needed to build one: print files, drawings, wiring, parts list, build guide and software.

## It follows the conversation

Four microphones find the direction of a voice and a camera finds faces. The head turns 150° to each side, 35° up and 15° down.

![The robot turning between two people as they talk](docs/pictures/follows.webp)

## Features

| | | |
|---|---|---|
| ![A conversation in French](docs/pictures/french.jpg) | ![A biology quiz](docs/pictures/quiz.jpg) | ![Help with maths](docs/pictures/maths.jpg) |
| **Language practice.** Conversation and pronunciation, in French so far | **Quizzes and flashcards** with spaced repetition | **Homework help,** one step at a time |
| ![A photo over the whole screen](docs/pictures/photo.jpg) | ![A study video at night](docs/pictures/night.jpg) | ![The back of the robot](docs/pictures/back.jpg) |
| **Photos and videos** as large as the screen | **Night mode** with a dim screen and a ring of light in the base | **One cable,** at the back |

It also handles calendar, mail, shopping lists, timers and music, and can watch over a home server.

![Nine things on its screen: a flashcard, a quiz, maths, a photo, a video, the calendar, a timer, music and the weather](docs/pictures/screens.webp)

**Approval first.** Nothing is sent without a touch or a spoken yes, and spending always needs a touch. A switch on the base cuts the power to the microphones and the camera.

## Inside

{{W}} mm wide, {{H}} mm tall, with the computer in the head and the power supply parts in the base.

| | |
|---|---|
| ![Every part of the robot, pulled apart, with its name](docs/pictures/exploded.jpg) | ![The open base from above, with the name of each part](docs/pictures/inside-base.jpg) |

## Building one

| File | Contents |
|---|---|
| [docs/BUILD-GUIDE.pdf](docs/BUILD-GUIDE.pdf) | **The starting point.** Every step from printing to the first "Hey buddy", with a test after each part |
| [docs/parts-list.xlsx](docs/parts-list.xlsx) | Parts to buy, with links and prices, sorted by shop; every printed part and every screw |
| [docs/blueprints.pdf](docs/blueprints.pdf) | Drawings with measurements of the whole robot and of each printed part |
| [docs/wiring.pdf](docs/wiring.pdf) | Wiring, power, the three solder boards hole by hole, and all {{WIRES}} wires |
| [docs/DATA-SHEET.pdf](docs/DATA-SHEET.pdf) | The robot on two pages |
| [docs/SPEC.pdf](docs/SPEC.pdf) | The full technical specification, also as [text](docs/SPEC.md) |
| [enclosure/print/](enclosure/print/) | Print files, already turned the right way up |
| [enclosure/desk_buddy.step](enclosure/desk_buddy.step) | The whole robot for CAD programs |
| [enclosure/front-film.dxf](enclosure/front-film.dxf) | The outline of the clear front film |

**Requirements:** a 3D printer with a {{BED}} mm bed that can print flame-retardant plastic (preferably a closed one), a soldering iron, a multimeter, some soldering experience, and about ${{COST}} for parts before shipping and tax.

## Software

| Folder | Contents |
|---|---|
| [software/](software/) | The robot, the hub for a home server, and their tests |
| [simulator/](simulator/) | A page that plays through everything the screen does, with made-up mail, people and shops. Its voice is computer-made, with Supertonic 3 |

Three ways to try it without a robot:

| Open | Result |
|---|---|
| [The simulator](https://chewyvkb.github.io/Desk-Buddy/simulator/) | A tour in the browser, nothing to install. The answers are prepared, so it shows how the robot behaves, not how clever it is. Offline: [simulator/index.html](simulator/index.html) |
| `Start Desk Buddy.cmd` | The real program with a drawn body, on a Windows PC. It takes typed requests and button presses. The first start sets it up over the internet and asks before installing Python |
| `Start Desk Buddy with voice.cmd` | The same, with the PC's microphone and speakers |

Flashcards, timers and lists work without any account. Real conversation needs a language model, in the cloud or on a local machine: see [software/README.md](software/README.md), which also covers Mac and Linux.

## Project status

As of {{DATE}}:

* The body, the wiring and the papers are finished **on the computer**. No robot has been built yet.
* Sizes of bought parts come from their makers' pages. Where a maker gives none, the guide says so and names what to measure first.
* Strength, heat, balance and power are calculated, not measured, and no engineer has checked them. **Someone qualified should check the design before use.** Keep the robot away from small children.
* **Protection is designed in, but untested:** fuses, a guard against too much voltage, a heat cut-out, and flame-retardant plastic. A finished robot should not run alone or overnight until every test in the build guide has passed.
* The software passes {{TESTS}} automatic tests on a PC. It has not run on the robot's own computer yet.

Open points and next steps are in [STATUS.md](https://github.com/ChewyVKB/Desk-Buddy/blob/main/STATUS.md). Mistakes, test results and finished builds can be reported under [Issues](https://github.com/ChewyVKB/Desk-Buddy/issues).

## Licence

Free to use, change, share and sell, as long as the credit stays.

| Part | Licence |
|---|---|
| Software, simulator code and scripts | [MIT](LICENSE.md#software-mit) |
| Design, print files, drawings, papers and pictures | [CC BY 4.0](LICENSE.md#design-and-papers-cc-by-40) |

Credit line: *Desk Buddy by ChewyVKB, https://github.com/ChewyVKB/Desk-Buddy*. Fonts, KaTeX and the simulator's recorded voice have terms of their own: see [LICENSE.md](LICENSE.md). Everything comes without warranty.

The earlier round version is in [older/](older/), early drafts are in [sketches/](sketches/), and the scripts that make the drawings and papers are in [making/](making/).
