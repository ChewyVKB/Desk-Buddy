# Desk Buddy

A desk robot with a wide touch screen for a face, {{W}} mm wide and {{H}} mm tall. It turns and nods to look at whoever is talking, drills French, quizzes you for school, and handles calendar, mail and shopping lists. Nothing is sent or bought without your finger or your voice. One switch cuts the power to its microphones and camera.

![Desk Buddy](docs/pictures/hero.jpg)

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
| [enclosure/desk_buddy.step](enclosure/desk_buddy.step) | The whole robot for CAD programs; [look at it in 3D](https://claude.ai/artifact/Gw2LM2VEkDNMKmpsgH72G2) |
| [enclosure/front-film.dxf](enclosure/front-film.dxf) | The outline of the clear front film |

You need a 3D printer with a {{BED}} mm bed that can print flame-retardant plastic (a closed one is best), a soldering iron, a multimeter, and about ${{COST}} for parts before shipping and tax.

## The software

| Folder | What is in it |
|---|---|
| [software/](software/) | The robot, the hub for a home server, and their tests |
| [simulator/](simulator/) | A page that plays through everything the screen does, with made-up mail, people and shops |

**Try it on a PC first.** Three ways, from quick to real:

| Open this | What you get |
|---|---|
| [simulator/index.html](simulator/index.html) | A tour in your browser. Nothing to install |
| `Start Desk Buddy.cmd` | The robot's real program with a drawn body. Type to it, press buttons, watch it follow people. The first start sets it up and needs the internet; it asks before it installs Python |
| `Start Desk Buddy with voice.cmd` | The same, but you talk to it through the PC's microphone and speakers |

Flashcards, timers and lists work without any account. For real conversation it needs a language model: see [software/README.md](software/README.md). On a Mac or Linux, the same file says what to type.

## Where it stands, {{DATE}}

* The body, the wiring and the papers are finished **on the computer**. Nobody has built one yet.
* Sizes of bought parts come from their makers' pages. Where a maker gives none, the guide says so and tells you what to measure first.
* Strength, heat, balance and power are calculated, not measured. No engineer has checked them. **Have someone qualified look at it before you use it**, and keep it away from small children.
* **Protection is designed in, but untested:** fuses, a guard against too much voltage, a heat cut-out, and flame-retardant plastic. Don't leave the robot running alone or overnight until every test in the build guide has passed on your own robot.
* The robot's software passes {{TESTS}} automatic tests on a PC. It has not run on the robot's own computer yet.

The earlier round version is in [older/](older/), and the drafts that led here are in [sketches/](sketches/). Where the project stands and what comes next is in [STATUS.md](STATUS.md); the scripts that make the drawings and papers are in [making/](making/).
