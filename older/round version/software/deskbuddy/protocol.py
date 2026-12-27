"""What the robot and the hub say to each other.

One WebSocket, one JSON object per message, and `t` names the kind. Both sides check every message against
these classes, so a bug on one side shows up as a refused message and never as odd behaviour on the other.
Sound never travels here: the robot turns speech into text (or asks the hub's speech endpoint to), and only text
crosses this link.
"""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter

VERSION = 1
MAX_MESSAGE = 6 * 1024 * 1024  # a 1600-pixel JPEG in base64 fits with room to spare

Lang = Literal["en", "fr"]
Mode = Literal["idle", "listening", "thinking", "speaking", "sleeping"]
Gesture = Literal["nod", "shake", "curious", "perk", "happy", "sad", "wink"]


class Message(BaseModel):
    model_config = ConfigDict(extra="forbid")


# -- robot to hub ---------------------------------------------------------------------------------


class Hello(Message):
    t: Literal["hello"] = "hello"
    v: int = VERSION
    device: str = Field(max_length=40)
    public_key: str = Field("", description="The robot's Ed25519 key, base64url. Tool servers trust only this key.")


class Heard(Message):
    """Something was said to the robot, or typed."""

    t: Literal["heard"] = "heard"
    text: str = Field(max_length=20_000)
    via: Literal["voice", "typed"] = "voice"
    who: str = Field("", max_length=80)


class Tap(Message):
    """A finger on the screen, or a command the robot understood by itself."""

    t: Literal["tap"] = "tap"
    do: Literal["wake", "stop", "close", "flip", "rate", "answer", "next", "pop", "music", "french", "guest",
                "sleep", "brain", "replay", "cards"]
    value: str | int | bool = ""


class Verdict(Message):
    """The answer to a Confirm. `token` is present only for a yes, and only the robot can make one."""

    t: Literal["verdict"] = "verdict"
    id: str
    answer: Literal["yes", "no", "change"]
    words: str = Field("", max_length=2000)
    token: str = Field("", max_length=4000)


class Photo(Message):
    t: Literal["photo"] = "photo"
    req: str
    jpeg: str = ""
    problem: str = ""


class State(Message):
    """What the body knows. Sent when it changes."""

    t: Literal["state"] = "state"
    private: bool = False
    someone: bool = False
    people: list[str] = []
    speaking: bool = False
    trouble: list[str] = []


class Sync(Message):
    """Work done while the hub was away. Every row has its own id, so sending it twice changes nothing."""

    t: Literal["sync"] = "sync"
    cards: list[dict[str, Any]] = []
    reviews: list[dict[str, Any]] = []
    reminders: list[dict[str, Any]] = []
    items: list[dict[str, Any]] = []


class Ping(Message):
    t: Literal["ping"] = "ping"
    n: int = 0


# -- hub to robot ---------------------------------------------------------------------------------


class Welcome(Message):
    t: Literal["welcome"] = "welcome"
    v: int = VERSION
    hub: str = "hub"


class Snapshot(Message):
    """The hub's copy of cards, reviews, reminders and lists, so the robot can carry on alone."""

    t: Literal["snapshot"] = "snapshot"
    cards: list[dict[str, Any]] = []
    reviews: list[dict[str, Any]] = []
    reminders: list[dict[str, Any]] = []
    items: list[dict[str, Any]] = []


class Say(Message):
    t: Literal["say"] = "say"
    text: str = Field(max_length=2000)
    lang: Lang = "en"


class Chime(Message):
    t: Literal["chime"] = "chime"


class Done(Message):
    """The hub has finished its turn. `listen` opens the microphone once the robot stops speaking."""

    t: Literal["done"] = "done"
    listen: bool = False
    patience: float = Field(7.0, ge=1, le=60)
    pause: float = Field(0.9, ge=0.3, le=4)


class Hush(Message):
    t: Literal["hush"] = "hush"


class Thinking(Message):
    t: Literal["thinking"] = "thinking"


class View(Message):
    """A card for the screen, or `face` for none."""

    t: Literal["view"] = "view"
    kind: str = Field(max_length=20)
    data: dict[str, Any] = {}


class Caption(Message):
    t: Literal["caption"] = "caption"
    role: Literal["you", "buddy"]
    text: str
    final: bool = True


class Feel(Message):
    t: Literal["feel"] = "feel"
    name: Gesture


class Confirm(Message):
    """Please ask the person. The robot writes the question itself from `scope` and `payload`; it never shows
    wording that came from the hub, because the hub also reads mail and web pages."""

    t: Literal["confirm"] = "confirm"
    id: str
    audience: str = Field(max_length=40)
    scope: str = Field(max_length=60)
    payload: dict[str, Any]
    careful: list[str] = []
    seconds: float = 120


class ConfirmGone(Message):
    t: Literal["confirm_gone"] = "confirm_gone"
    id: str


class Look(Message):
    t: Literal["look"] = "look"
    req: str
    why: str = Field("", max_length=80)


class Music(Message):
    t: Literal["music"] = "music"
    action: Literal["play", "pause", "stop"]
    track: dict[str, Any] | None = None
    more: int = 0


class Status(Message):
    t: Literal["status"] = "status"
    french: bool = False
    guest: bool = False
    asleep: bool = False
    brain: str = ""
    due_cards: int = 0
    timers: list[dict[str, Any]] = []
    next_event: str = ""


class Toast(Message):
    t: Literal["toast"] = "toast"
    text: str = Field(max_length=400)
    title: str = ""


class Pong(Message):
    t: Literal["pong"] = "pong"
    n: int = 0


FromRobot = Hello | Heard | Tap | Verdict | Photo | State | Sync | Ping
FromHub = (Welcome | Snapshot | Say | Chime | Done | Hush | Thinking | View | Caption | Feel | Confirm | ConfirmGone
           | Look | Music | Status | Toast | Pong)

_robot: TypeAdapter[FromRobot] = TypeAdapter(Annotated[FromRobot, Field(discriminator="t")])
_hub: TypeAdapter[FromHub] = TypeAdapter(Annotated[FromHub, Field(discriminator="t")])


def from_robot(raw: str | bytes) -> FromRobot:
    return _robot.validate_json(raw)


def from_hub(raw: str | bytes) -> FromHub:
    return _hub.validate_json(raw)
