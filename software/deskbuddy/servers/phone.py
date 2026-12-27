"""Notifications to your own phone, through ntfy."""

from __future__ import annotations

import logging
from typing import Any

from ..config import Secrets
from ..problem import ToolProblem
from .base import Kit

log = logging.getLogger(__name__)


async def push(kit: Kit, text: str, *, title: str = "Desk Buddy", link: str = "", urgent: bool = False) -> None:
    """The topic is the only key on ntfy.sh, so it is kept like a password, in secrets/phone.env."""
    mine = Secrets("phone") if kit.secrets.service != "phone" else kit.secrets
    topic = kit.secrets.get("NTFY_TOPIC") or mine.get("NTFY_TOPIC")
    if not topic:
        raise ToolProblem("The phone isn't connected yet: it needs NTFY_TOPIC in secrets/phone.env.")
    token = kit.secrets.get("NTFY_TOKEN") or mine.get("NTFY_TOKEN")
    message: dict[str, Any] = {"topic": topic, "title": title, "message": text, "priority": 4 if urgent else 3}
    if link:
        if not link.startswith("https://"):
            raise ToolProblem("A link must start with https://")
        message["click"] = link
    reply = await kit.http.post(kit.cfg.servers.phone.ntfy_url.rstrip("/") + "/", json=message,
                                headers={"Authorization": f"Bearer {token}"} if token else {})
    if reply.status_code >= 400:
        log.warning("ntfy answered %s", reply.status_code)
        raise ToolProblem("The phone notification could not be sent.")
