"""Google's sign-in for installed apps. You approve in your own browser; Google sends a code to this machine."""

from __future__ import annotations

import base64
import hashlib
import secrets
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlencode, urlsplit

import httpx2 as httpx

from ..config import Secrets
from .calendar import SCOPE, TOKEN_URL, save_token

PORT = 8765


def sign_in(folder: Path, show: Any = print) -> None:
    mine = Secrets("calendar")
    client_id, client_secret = mine.get("GOOGLE_CLIENT_ID"), mine.get("GOOGLE_CLIENT_SECRET")
    if not client_id or not client_secret:
        raise SystemExit("Put GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET in secrets/calendar.env first (see the guide).")
    verifier, state = secrets.token_urlsafe(64), secrets.token_urlsafe(24)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    back = f"http://127.0.0.1:{PORT}"
    got: dict[str, str] = {}

    class Catch(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            query = {k: v[0] for k, v in parse_qs(urlsplit(self.path).query).items()}
            good = secrets.compare_digest(query.get("state", ""), state) and "code" in query
            if good:
                got.update(query)
            self.send_response(200 if good else 400)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.end_headers()
            self.wfile.write(b"Connected. You can close this page." if good else b"That didn't work.")

        def log_message(self, *_: Any) -> None:
            pass

    show("Open this address in the browser on this computer:\n")
    show("https://accounts.google.com/o/oauth2/v2/auth?" + urlencode({
        "client_id": client_id, "redirect_uri": back, "response_type": "code", "scope": SCOPE, "state": state,
        "code_challenge": challenge, "code_challenge_method": "S256", "access_type": "offline", "prompt": "consent"}))
    with HTTPServer(("127.0.0.1", PORT), Catch) as server:
        while not got:
            server.handle_request()
    reply = httpx.post(TOKEN_URL, data={
        "client_id": client_id, "client_secret": client_secret, "code": got["code"], "code_verifier": verifier,
        "grant_type": "authorization_code", "redirect_uri": back})
    if reply.status_code != 200 or "refresh_token" not in reply.json():
        raise SystemExit(f"Google did not give a lasting sign-in ({reply.status_code}). Try again.")
    save_token(folder, reply.json()["refresh_token"])
    show("Signed in. The robot can now see and change calendar events, and nothing else.")
