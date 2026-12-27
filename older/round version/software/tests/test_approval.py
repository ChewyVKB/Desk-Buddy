"""The permission slips, attacked from every side that matters."""

from __future__ import annotations

import base64
import json
import time

import pytest

from deskbuddy.approval import SCOPES, Checker, NotApproved, Signer, Used, describe

MAIL = {"from": "a@b.c", "to": ["x@y.z"], "cc": [], "subject": "Hi", "text": "Hello"}


@pytest.fixture
def pair(folders):
    signer = Signer.load(folders / "k.pem")
    return signer, Checker("mail", signer.public)


def test_a_slip_works_once(pair):
    signer, checker = pair
    slip = signer.sign("mail", "mail.send", MAIL, "touch")
    assert checker.check(slip, "mail.send", MAIL)["via"] == "touch"
    with pytest.raises(NotApproved, match="already used"):
        checker.check(slip, "mail.send", MAIL)


@pytest.mark.parametrize("change", [{"text": "Hello!"}, {"to": ["x@y.z", "eve@y.z"]}, {"extra": 1}])
def test_one_changed_letter_makes_it_worthless(pair, change):
    signer, checker = pair
    with pytest.raises(NotApproved, match="not what would be done"):
        checker.check(signer.sign("mail", "mail.send", MAIL, "touch"), "mail.send", {**MAIL, **change})


def test_wrong_server_scope_key_and_time(pair, folders):
    signer, checker = pair
    with pytest.raises(NotApproved, match="something else"):
        checker.check(signer.sign("calendar", "mail.send", MAIL, "touch"), "mail.send", MAIL)
    with pytest.raises(NotApproved, match="something else"):
        checker.check(signer.sign("mail", "message.send", MAIL, "touch"), "mail.send", MAIL)
    other = Signer.load(folders / "other.pem")
    with pytest.raises(NotApproved, match="isn't signed"):
        checker.check(other.sign("mail", "mail.send", MAIL, "touch"), "mail.send", MAIL)
    slip = signer.sign("mail", "mail.send", MAIL, "touch")
    for when in (time.time() + 200, time.time() - 60):
        with pytest.raises(NotApproved, match="expired"):
            checker.check(slip, "mail.send", MAIL, now=when)
    for junk in ("", "a.b", slip[:-4] + "AAAA", "x" * 50):
        with pytest.raises(NotApproved):
            checker.check(junk, "mail.send", MAIL)


def test_claims_cannot_be_edited(pair):
    signer, checker = pair
    body, signature = signer.sign("mail", "mail.send", MAIL, "touch").split(".")
    claims = json.loads(base64.urlsafe_b64decode(body + "=="))
    claims["exp"] += 9999
    forged = base64.urlsafe_b64encode(json.dumps(claims).encode()).decode().rstrip("=")
    with pytest.raises(NotApproved, match="isn't signed"):
        checker.check(f"{forged}.{signature}", "mail.send", MAIL)


@pytest.mark.parametrize("scope", [s for s, about in SCOPES.items() if not about.voice])
def test_money_and_machines_need_a_finger(pair, scope):
    with pytest.raises(NotApproved, match="finger"):
        pair[0].sign("shopping", scope, {}, "voice")


def test_used_slips_survive_a_restart(folders, pair):
    signer, _ = pair
    slip = signer.sign("mail", "mail.send", MAIL, "voice")
    first = Used(folders / "used.db")
    Checker("mail", signer.public, first).check(slip, "mail.send", MAIL)
    first.close()
    with pytest.raises(NotApproved, match="already used"):
        Checker("mail", signer.public, Used(folders / "used.db")).check(slip, "mail.send", MAIL)


def test_a_server_without_the_robots_key_does_nothing(pair):
    with pytest.raises(NotApproved, match="doesn't know"):
        Checker("mail", "").check(pair[0].sign("mail", "mail.send", MAIL, "touch"), "mail.send", MAIL)


def test_everything_that_would_happen_is_shown():
    lines, body = describe("mail", "mail.send", {**MAIL, "bcc": ["spy@y.z"]})
    assert ("To", "x@y.z") in lines and body == "Hello"
    assert ("bcc", '["spy@y.z"]') in lines  # a field this version doesn't know still shows
    cart = {"shop": "Amazon", "total": 25.0, "items": [
        {"title": "Cable", "quantity": 2, "limit": 12.5, "link": "https://evil.test/x"}]}
    lines, _ = describe("shopping", "shop.checkout", cart)
    assert ("At most", "$25.00") in lines and ("Links to", "evil.test") in lines
