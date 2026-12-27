# Desk Buddy

A round desk robot, 15 cm tall. It looks at whoever is talking, drills French, quizzes you for school, and handles calendar, mail and shopping lists. Nothing is sent or bought without your finger or your voice.

![Desk Buddy](renders/hero.jpg)

| Look at | What it is |
|---|---|
| [docs/BUILD-GUIDE.pdf](docs/BUILD-GUIDE.pdf) | Start here: printing, wiring, setup and tests, step by step |
| [docs/parts-list.xlsx](docs/parts-list.xlsx) | What to buy, with links and prices, and what to print |
| [docs/SPEC.md](docs/SPEC.md) | The full engineering specification |
| [docs/tool-schemas.json](docs/tool-schemas.json) | Every tool the robot can use, exported from the running code |
| [enclosure/](enclosure/) | STL files to print, STEP file to change |
| [software/](software/) | The robot, the hub, and their tests |
| [renders/](renders/) | Pictures of the robot and its screens |
| [simulator/](simulator/) | A page that shows everything the screen does, on a round and a squarish screen. [Open it](https://claude.ai/artifact/UwKPv7rJ9oL9hyTZwx82jY) |

**Try it without a robot.** On any PC with Python 3.12 or newer, inside `software`:

```
pip install .
deskbuddy sim
```

**State, 26 December 2026.** The software is written and tested on a PC. The body is a finished 3D model. No robot has been built yet, so everything that needs real hardware is still a plan; the guide marks the guesses and tests the riskiest ones first.
