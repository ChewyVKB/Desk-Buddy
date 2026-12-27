"""Settings (buddy.yaml) and secrets (one small file per service).

The same buddy.yaml works on the robot and on the hub. Secrets never go in it: each tool server reads only its own
file in secrets/, so the mail server can't see the calendar's sign-in and the language model sees none of them.
"""

from __future__ import annotations

import os
import re
import secrets as _secrets
from pathlib import Path
from typing import Any, Literal
from zoneinfo import ZoneInfo

import yaml
from pydantic import BaseModel, ConfigDict, Field, field_validator

Effort = Literal["low", "medium", "high", "xhigh", "max"]


class _Section(BaseModel):
    # A typo in the YAML is an error that names the key, not a silently ignored line.
    model_config = ConfigDict(extra="forbid")


class You(_Section):
    name: str = "friend"
    timezone: str = "America/New_York"
    latitude: float | None = None
    longitude: float | None = None
    place: str = ""
    units: Literal["imperial", "metric"] = "imperial"
    french_level: Literal["A0", "A1", "A2", "B1", "B2", "C1"] = "A1"
    about: str = ""

    @field_validator("timezone")
    @classmethod
    def _tz(cls, v: str) -> str:
        try:
            ZoneInfo(v)
        except Exception as exc:
            raise ValueError(f"{v!r} is not a time zone name like America/New_York") from exc
        return v


class Hub(_Section):
    # Where the robot finds the hub. Empty means the robot runs everything itself.
    url: str = ""
    # The hub's own certificate, copied to the robot by `deskbuddy pair`. The robot trusts nothing else.
    certificate: str = ""
    host: str = "127.0.0.1"
    port: int = 8790
    names: list[str] = ["buddy-hub.local"]
    # How long the link may be silent before the robot carries on alone.
    failover_seconds: float = Field(4.0, ge=1, le=60)


class ClaudeCfg(_Section):
    enabled: bool = True
    model: str = "claude-opus-5-6"
    chat_effort: Effort = "low"
    study_effort: Effort = "medium"
    deep_effort: Effort = "high"
    web_search: bool = True
    daily_budget_usd: float = 3.0


class OpenAICompatible(_Section):
    """Ollama, LM Studio, llama.cpp, vLLM or OpenAI: anything with /v1/chat/completions."""

    base_url: str
    model: str
    api_key: str = Field("", description="The NAME of a line in secrets/brain.env, never the key itself")
    vision: bool = False
    tools: bool = True
    # True for a model that runs in the house. Only these may be used when the internet is away.
    local: bool = False


class Brain(_Section):
    default: str = "claude"
    # Tried in order when the one in charge can't answer.
    fallbacks: list[str] = []
    claude: ClaudeCfg = ClaudeCfg()
    others: dict[str, OpenAICompatible] = {}
    new_conversation_after_minutes: float = 20


class Speech(_Section):
    wake_phrases: list[str] = ["hey buddy"]
    wake_sensitivity: float = Field(0.5, ge=0, le=1)
    wake_second_look: bool = True
    follow_up_seconds: float = 7
    pause_ends_turn_seconds: float = 0.9
    threads: int = 3
    # An OpenAI-compatible speech server. Empty uses the hub's; the robot's own models step in if it is away.
    server: str = ""
    server_hears_with: str = Field("parakeet", description="the model name sent to that server for listening")
    server_speaks_with: str = Field("supertonic", description="and for speaking")
    server_voice: str = "buddy-en"
    server_french_voice: str = "buddy-fr"
    speaker: int = Field(6, ge=0, le=9)
    quality_steps: int = Field(6, ge=2, le=16)
    speed: float = Field(1.08, ge=0.5, le=2)
    french_speed: float = Field(0.92, ge=0.5, le=2)


class Audio(_Section):
    enabled: bool = True
    input_device: str = ""
    output_device: str = ""
    # True for the XVF3800, which removes the robot's own voice from what it hears. With an ordinary microphone
    # leave this false: the robot then stops listening while it talks.
    echo_cancelled: bool = False
    volume: float = Field(0.8, ge=0, le=1)
    # Full volume never goes past this part of what the amplifier can do. Measured once, with `deskbuddy calibrate voice`:
    # a steady tone may draw 0.30 A at 12 V.
    loudest: float = Field(0.5, gt=0, le=1)


class Neck(_Section):
    enabled: bool = True
    port: str = "/dev/buddy-neck"
    # True when the motors hang on the computer's own serial pins, which also hear everything they send.
    echo: bool = True
    baud: int = 1_000_000
    pan_id: int = 1
    tilt_id: int = 2
    pan_sign: int = 1
    tilt_sign: int = 1
    pan_limit: float = Field(150, gt=0, le=150)
    tilt_down: float = Field(15, ge=0, le=15)
    tilt_up: float = Field(35, ge=0, le=35)
    max_speed: float = Field(140, gt=0, le=240, description="degrees per second")
    max_acceleration: float = Field(420, gt=0, le=1200, description="degrees per second squared")
    # Together with the light ring and the loudness these keep the worst second at 23.7 W, and the supply gives 27.
    pan_current_ma: int = Field(300, ge=50, le=600)
    tilt_current_ma: int = Field(600, ge=50, le=600)


class Eyes(_Section):
    enabled: bool = True
    camera: str = "0"  # a number, or a path like /dev/v4l/by-id/...
    horizontal_fov: float = 66
    vertical_fov: float = 40
    fps: float = 12
    follow: Literal["speaker", "anyone", "off"] = "speaker"
    recognise_people: bool = False


class MicBoard(_Section):
    enabled: bool = True
    # What the board calls "0", measured from the robot's nose, and which way it counts. `deskbuddy calibrate ears`.
    zero_offset: float = 0
    sign: int = 1


class Ring(_Section):
    enabled: bool = True
    leds: int = Field(70, ge=1, le=300)
    brightness: float = Field(0.25, ge=0, le=0.4)
    spi: str = "/dev/spidev0.0"
    front: int = Field(0, ge=0, description="which light sits at the robot's nose")
    direction: Literal[1, -1] = 1  # -1 when the strip runs the other way round


class Pins(_Section):
    """Numbers as the Raspberry Pi counts them (GPIO/BCM)."""

    enabled: bool = True
    privacy: int = 17
    buzzer: int = 18


class Screen(_Section):
    brightness: float = Field(0.85, gt=0, le=1)
    night: float = Field(0.25, gt=0, le=1, description="during quiet hours")
    asleep: float = Field(0.03, ge=0, le=1)
    # An HDMI screen has no lamp the computer can turn down, so asleep means picture off. False if touch then stops.
    off_when_asleep: bool = True
    output: str = "HDMI-A-1"


class Robot(_Section):
    name: str = "buddy"
    port: int = 8791
    screen: Screen = Screen()
    audio: Audio = Audio()
    neck: Neck = Neck()
    eyes: Eyes = Eyes()
    mic_board: MicBoard = MicBoard()
    ring: Ring = Ring()
    pins: Pins = Pins()
    # False: even letters and invitations need a finger on the screen, never a spoken yes.
    voice_may_approve: bool = True


class Study(_Section):
    homework_style: Literal["guide", "answer"] = "guide"
    pop_quizzes: bool = False
    pop_quiz_hours: tuple[int, int] = (16, 20)
    pop_quizzes_per_day: int = Field(2, ge=1, le=8)
    new_cards_per_day: int = 15


class Quiet(_Section):
    start: str = "22:30"
    end: str = "07:30"

    @field_validator("start", "end")
    @classmethod
    def _hhmm(cls, v: str) -> str:
        if not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", v):
            raise ValueError('use 24-hour HH:MM in quotes, like "22:30"')
        return v


class CalendarServer(_Section):
    enabled: bool = False
    url: str = ""
    calendar_ids: list[str] = ["primary"]
    # Read-only calendars by private link: a name, and the line in secrets/calendar.env that holds the link.
    feeds: dict[str, str] = {}
    heads_up_minutes: int = 10


class MailServer(_Section):
    enabled: bool = False
    url: str = ""
    address: str = ""
    imap_host: str = "imap.gmail.com"
    smtp_host: str = "smtp.gmail.com"
    smtp_port: int = 587
    important_senders: list[str] = []
    announce: Literal["off", "important"] = "important"
    check_minutes: float = Field(5, ge=1)


class MessagesServer(_Section):
    enabled: bool = False
    url: str = ""
    homeserver: str = ""


class PhoneServer(_Section):
    ntfy_url: str = "https://ntfy.sh"


class ShoppingServer(_Section):
    enabled: bool = True
    url: str = ""
    shop: str = "Amazon"
    domain: str = "www.amazon.com"
    per_order_usd: float = Field(60, ge=0)
    per_day_usd: float = Field(100, ge=0)
    per_month_usd: float = Field(250, ge=0)
    most_items: int = Field(10, ge=1, le=50)


class MediaServer(_Section):
    enabled: bool = True
    url: str = ""
    jellyfin_url: str = ""
    searxng_url: str = ""


class WeatherServer(_Section):
    enabled: bool = True
    url: str = ""


class Servers(_Section):
    """The tool servers that come with Desk Buddy. An empty `url` runs one inside the hub."""

    calendar: CalendarServer = CalendarServer()
    mail: MailServer = MailServer()
    messages: MessagesServer = MessagesServer()
    phone: PhoneServer = PhoneServer()
    shopping: ShoppingServer = ShoppingServer()
    media: MediaServer = MediaServer()
    weather: WeatherServer = WeatherServer()


class McpServer(_Section):
    """Any other MCP server: Home Assistant, Proxmox, notes, your own."""

    url: str
    token: str = Field("", description="The NAME of a line in secrets/mcp.env")
    # Tools that may run without asking. Everything else needs a finger on the screen, every time.
    allow: list[str] = []


class Agents(_Section):
    """The bridge that lets the hub hand work to Claude Code and Codex on another machine."""

    url: str = ""


class Memory(_Section):
    # An OpenAI-compatible /v1/embeddings server in the house. Empty searches by words alone.
    embeddings_url: str = ""
    embeddings_model: str = ""
    notes_folder: str = ""


class Config(_Section):
    you: You = You()
    hub: Hub = Hub()
    robot: Robot = Robot()
    brain: Brain = Brain()
    speech: Speech = Speech()
    study: Study = Study()
    quiet: Quiet = Quiet()
    servers: Servers = Servers()
    mcp: dict[str, McpServer] = {}
    agents: Agents = Agents()
    memory: Memory = Memory()

    @property
    def tz(self) -> ZoneInfo:
        return ZoneInfo(self.you.timezone)


def config_dir() -> Path:
    return Path(os.environ.get("DESKBUDDY_CONFIG") or Path.home() / ".config" / "deskbuddy")


def data_dir() -> Path:
    path = Path(os.environ.get("DESKBUDDY_DATA") or Path.home() / ".local" / "share" / "deskbuddy")
    path.mkdir(parents=True, exist_ok=True)
    return path


def models_dir() -> Path:
    return Path(os.environ.get("DESKBUDDY_MODELS") or data_dir() / "models")


def _over(under: Any, over: Any) -> Any:
    if isinstance(under, dict) and isinstance(over, dict):
        return {**under, **{k: _over(under.get(k), v) for k, v in over.items()}}
    return over


def load(path: Path | None = None) -> Config:
    """buddy.yaml is yours. What pairing and calibration found out is kept apart, in found.yaml, and laid over it."""
    path = path or config_dir() / "buddy.yaml"
    raw: Any = yaml.safe_load(path.read_text(encoding="utf-8")) if path.exists() else {}
    found = data_dir() / "found.yaml"
    if found.exists():
        raw = _over(raw or {}, yaml.safe_load(found.read_text(encoding="utf-8")) or {})
    return Config.model_validate(raw or {})


def keep(**sections: Any) -> None:
    """Remember something that was measured or paired."""
    path = data_dir() / "found.yaml"
    old = yaml.safe_load(path.read_text(encoding="utf-8")) if path.exists() else {}
    new = _over(old or {}, sections)
    Config.model_validate(new)  # never write something that couldn't be read back
    path.write_text("# Written by `deskbuddy pair` and `deskbuddy calibrate`. It wins over buddy.yaml.\n"
                    + yaml.safe_dump(new, sort_keys=False), encoding="utf-8")


class Secrets:
    """One service's secrets: secrets/<service>.env, or the environment when it runs in its own container."""

    def __init__(self, service: str, values: dict[str, str] | None = None) -> None:
        self.service = service
        self._values = values if values is not None else self._read(config_dir() / "secrets" / f"{service}.env")

    @staticmethod
    def _read(path: Path) -> dict[str, str]:
        found: dict[str, str] = {}
        if path.exists():
            for line in path.read_text(encoding="utf-8").splitlines():
                key, mark, value = line.strip().partition("=")
                if mark and not key.startswith("#"):
                    found[key.strip()] = value.strip().strip("\"'")
        return found

    def get(self, name: str) -> str:
        return (self._values.get(name) or os.environ.get(name, "")).strip() if name else ""

    def __repr__(self) -> str:
        return f"<secrets of {self.service}>"  # never the values


def link_keys(path: Path | None = None) -> dict[str, str]:
    """Two access keys: `robot` opens the link, `agent` only lets a coding agent speak, show and ask."""
    path = path or data_dir() / "keys.env"
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.writelines(f"{name}={_secrets.token_urlsafe(32)}\n" for name in ("robot", "agent"))
    return dict(line.strip().split("=", 1) for line in path.read_text(encoding="utf-8").splitlines() if "=" in line)
