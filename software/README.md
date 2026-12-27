# Desk Buddy software

One Python package, two machines. The **robot** listens, speaks, sees, moves and signs approvals. The **hub** on a home server thinks, remembers and holds the accounts. If the hub or the internet goes away, the robot carries on with its own small copy.

## Try it now, without a robot

On Windows, double-click `Start Desk Buddy.cmd` one folder up. Anywhere else, from this folder, with Python 3.12 or newer:

```sh
python -m venv .venv
.venv/bin/pip install .          # Windows: .venv\Scripts\pip install .
.venv/bin/deskbuddy sim          # Windows: .venv\Scripts\deskbuddy sim
```

A drawn robot opens in the browser. It follows the pointer, turns to whoever is talking, and takes typed requests. Flashcards, timers and lists work without any account. For real conversation, put `ANTHROPIC_API_KEY=...` in `~/.config/deskbuddy/secrets/brain.env`, or point it at a local model in `buddy.yaml`. `deskbuddy sim --voice` also uses the computer's microphone and speakers, after `pip install ".[robot]"` and `deskbuddy fetch robot`.

## Install

| Where | How |
|---|---|
| Robot (Raspberry Pi OS 64-bit, with desktop) | `bash deploy/install.sh` |
| Hub (any Docker machine) | the steps at the top of `deploy/hub/compose.yaml` |
| Machine with Claude Code and Codex, optional | `pip install .`, `config/bridge.example.toml`, `deploy/deskbuddy-bridge.service` |

Settings live in one file, `config/buddy.example.yaml`, with a comment on every line that matters. Passwords go in `secrets/`, one file per service: see `config/secrets.example/README.md`.

## Commands

| Command | What it does |
|---|---|
| `deskbuddy robot` / `hub` / `sim` | run the robot, the hub or the simulator |
| `deskbuddy pair` | introduce robot and hub to each other, once |
| `deskbuddy check` | test every part, one line each, with what to do about a failure |
| `deskbuddy calibrate pan-servo`, `tilt-servo`, `neck`, `ears`, `eyes`, `ring`, `voice` | measure this robot |
| `deskbuddy bench` | how fast this machine hears and speaks |
| `deskbuddy timings` | how fast the running robot has been: answers and frames a second |
| `deskbuddy fetch` | download the speech and vision models, checked against their checksums |
| `deskbuddy google` | sign in to Google Calendar |
| `deskbuddy import words.csv --back fr` | make flashcards from a file: front, back, note |
| `deskbuddy learn NAME` | teach it a face (off by default) |
| `deskbuddy keys` | the address and key for coding agents |
| `deskbuddy serve mail` | run one tool server in its own container |
| `deskbuddy bridge` | let the hub hand work to Claude Code and Codex |

## Where things are

```
deskbuddy/
  edge/        the robot: ears, eyes, neck, lights, screen, link to the hub, signing
    ui/        the face and the cards (plain JavaScript, no build step)
  hub/         conversation, tools, approvals, memory, study sessions, planner, door for agents
    brain/     adapters: Claude, anything OpenAI-compatible, and the router between them
  servers/     MCP tool servers: calendar, mail, messages, shopping, media, weather, tutor
  speech/      wake word, speech to text, text to speech, and the chain that falls back
  approval.py  signed permission slips
  tutor.py     spaced repetition, marking, pronunciation
  bridge.py    runs Claude Code and Codex in listed folders
config/        examples to copy
deploy/        installers, service files, Docker files, exact package versions
tests/
```

## Tests

```sh
pip install ".[robot,dev]"
pytest
ruff check . && mypy deskbuddy
```

No test needs a network, an account or hardware. The ones for the screen use Chrome or Chromium and skip themselves without it.

## Updating

The robot and the hub install exact versions with checksums from `deploy/robot.lock` and `deploy/hub.lock`. To refresh them:

```sh
uv pip compile pyproject.toml --extra robot --extra build --python-version 3.13 --python-platform aarch64-manylinux_2_40 --only-binary :all: --generate-hashes -o deploy/robot.lock
uv pip compile pyproject.toml --extra build --python-version 3.13 --python-platform x86_64-manylinux_2_40 --only-binary :all: --generate-hashes -o deploy/hub.lock
```

## Licence

MIT, see [LICENSE](LICENSE). The fonts (Fredoka, Atkinson Hyperlegible) and KaTeX are included under their own licences, next to the files.
