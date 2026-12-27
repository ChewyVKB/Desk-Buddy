"""A shopping cart with a spending limit. It fills the cart; you press Buy.

There is no public way for a program to place an ordinary customer's Amazon order, and Amazon blocks shopping agents
that act inside customers' accounts. So the cart lives here. "Checkout" means: the robot shows the whole order with
a price ceiling, you approve it with a finger, and the product pages open on your phone, where you place the order in
the shop's own app. The limits are checked here, in this server, where the language model can't reach them.
"""

from __future__ import annotations

import re
import sqlite3
import threading
from datetime import datetime, timedelta
from typing import Annotated, Any, Protocol
from urllib.parse import quote_plus, urlsplit

from mcp.server import MCPServer
from mcp.server.mcpserver import Context
from mcp.types import CallToolResult
from pydantic import Field

from ..config import ShoppingServer
from ..problem import ToolProblem
from ..store import iso
from .base import CHANGES, READS, SENDS, Kit, answer, new_server, plain_errors
from .phone import push

SCHEMA = """
CREATE TABLE IF NOT EXISTS cart (
  id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL, link TEXT NOT NULL, quantity INTEGER NOT NULL,
  cents INTEGER NOT NULL, added TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS orders (
  id INTEGER PRIMARY KEY, at TEXT NOT NULL, cents INTEGER NOT NULL, items INTEGER NOT NULL, slip TEXT NOT NULL,
  summary TEXT NOT NULL);
"""
ASIN = re.compile(r"/(?:dp|gp/product|gp/aw/d)/([A-Z0-9]{10})(?=[/?]|$)")


class Shop(Protocol):
    """One shop. A shop with a real ordering interface can be added here; the limits and slips stay the same."""

    def link(self, title: str, address: str) -> str: ...
    async def hand_over(self, items: list[dict[str, Any]], total: str) -> str: ...


class YouPressBuy:
    def __init__(self, kit: Kit, cfg: ShoppingServer) -> None:
        self._kit, self._cfg = kit, cfg

    def link(self, title: str, address: str) -> str:
        """The product page when it really is on this shop's site, else a search for it."""
        if address:
            parts = urlsplit(address)
            home = self._cfg.domain.removeprefix("www.")
            host = (parts.hostname or "").lower()
            if parts.scheme != "https" or (host != home and not host.endswith("." + home)):
                raise ToolProblem(f"The link must start with https:// and be on {home}.")
            product = ASIN.search(parts.path)
            if product:
                return f"https://{self._cfg.domain}/dp/{product[1]}"
        return f"https://{self._cfg.domain}/s?k={quote_plus(title)}"

    async def hand_over(self, items: list[dict[str, Any]], total: str) -> str:
        for item in items:
            await push(self._kit, f"{item['quantity']} × {item['title']}, up to ${item['cents'] / 100:.2f} each",
                       title=f"Tap to buy on {self._cfg.shop}", link=item["link"])
        return (f"Approved, at most {total}. {len(items)} link{'s are' if len(items) != 1 else ' is'} on the phone. "
                "Nothing has been bought yet: the last tap is theirs, in the shop's own app.")


class Cart:
    def __init__(self, path: str, cfg: ShoppingServer) -> None:
        self.cfg = cfg
        self._db = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self._db.row_factory = sqlite3.Row
        self._db.executescript(SCHEMA)
        self._lock = threading.RLock()

    def run(self, sql: str, *args: Any) -> int:
        with self._lock:
            return self._db.execute(sql, args).rowcount

    def items(self) -> list[dict[str, Any]]:
        with self._lock:
            return [dict(r) for r in self._db.execute("SELECT * FROM cart ORDER BY id")]

    def total(self) -> int:
        return sum(i["cents"] * i["quantity"] for i in self.items())

    def approved_since(self, when: datetime) -> int:
        with self._lock:
            return int(self._db.execute("SELECT COALESCE(SUM(cents),0) FROM orders WHERE at>=?",
                                        (iso(when),)).fetchone()[0])

    def room(self, now: datetime) -> dict[str, int]:
        """What each limit still allows, in cents."""
        day = now.replace(hour=0, minute=0, second=0, microsecond=0)
        return {"this order": round(self.cfg.per_order_usd * 100),
                "today": round(self.cfg.per_day_usd * 100) - self.approved_since(day),
                "this month": round(self.cfg.per_month_usd * 100) - self.approved_since(day.replace(day=1))}

    def check(self, now: datetime) -> None:
        items, total = self.items(), self.total()
        if not items:
            raise ToolProblem("The cart is empty.")
        if sum(i["quantity"] for i in items) > self.cfg.most_items:
            raise ToolProblem(f"That is more than {self.cfg.most_items} things. The limit is in buddy.yaml.")
        for name, left in self.room(now).items():
            if total > left:
                raise ToolProblem(f"The cart comes to ${total / 100:.2f}, but the limit for {name} leaves "
                                  f"${max(0, left) / 100:.2f}. Only the person can change limits, in buddy.yaml.")


def build(kit: Kit, shop: Shop | None = None) -> MCPServer:
    cfg = kit.cfg.servers.shopping
    server = new_server("shopping", "A shopping cart with spending limits. It never places an order itself.")
    cart = Cart(str(kit.folder / "shopping.db"), cfg)
    where: Shop = shop or YouPressBuy(kit, cfg)

    def shown() -> dict[str, Any]:
        room = cart.room(kit.now())
        return {"items": [{"id": i["id"], "title": i["title"], "quantity": i["quantity"],
                           "limit": i["cents"] / 100, "link": i["link"]} for i in cart.items()],
                "total": cart.total() / 100, "left_today": max(0, min(room["today"], room["this month"])) / 100}

    def card() -> CallToolResult:
        data = shown()
        return answer(data if data["items"] else "The cart is empty.", view=("cart", {**data, "shop": cfg.shop}))

    @server.tool(annotations=READS, structured_output=False)
    @plain_errors
    async def show_cart() -> CallToolResult:
        """What is in the shopping cart, the highest it can cost, and how much the limits still allow."""
        return card()

    @server.tool(annotations=CHANGES, structured_output=False)
    @plain_errors
    async def add_to_cart(
            title: Annotated[str, Field(min_length=2, max_length=200, description="Exactly what to buy, specific "
                                        "enough to search for: brand, size, colour, count")],
            most_each: Annotated[float, Field(gt=0, le=5000, description="The most one may cost, in dollars. Take "
                                              "it from the person or a price you just looked up, never a guess")],
            quantity: Annotated[int, Field(ge=1, le=50)] = 1,
            link: Annotated[str, Field(max_length=500, description="The product page, if known")] = ""
            ) -> CallToolResult:
        """Put something in the shopping cart. Nothing is bought."""
        cart.run("INSERT INTO cart(title,link,quantity,cents,added) VALUES(?,?,?,?,?)", title.strip(),
                 where.link(title.strip(), link.strip()), quantity, round(most_each * 100), iso(kit.now()))
        return card()

    @server.tool(annotations=CHANGES, structured_output=False)
    @plain_errors
    async def change_cart(id: int, quantity: Annotated[int, Field(ge=0, le=50, description="0 takes it out")]
                          ) -> CallToolResult:
        """Change how many of something are in the cart, by its id from show_cart."""
        done = (cart.run("UPDATE cart SET quantity=? WHERE id=?", quantity, id) if quantity
                else cart.run("DELETE FROM cart WHERE id=?", id))
        if not done:
            raise ToolProblem("There is nothing in the cart with that id.")
        return card()

    @server.tool(annotations=SENDS, structured_output=False)
    @plain_errors
    async def checkout(ctx: Context) -> CallToolResult:
        """Ask the person to approve the cart. After a yes, the product links go to their phone, where they place the
        order themselves. Call it only when they asked to check out."""
        cart.check(kit.now())
        items = cart.items()
        payload = {"shop": cfg.shop, "total": cart.total() / 100, "items": [
            {"title": i["title"], "quantity": i["quantity"], "limit": i["cents"] / 100, "link": i["link"]}
            for i in items]}
        ask = kit.slip(ctx, "shop.checkout", payload)
        if ask:
            return ask
        done = await where.hand_over(items, f"${payload['total']:.2f}")
        cart.run("INSERT INTO orders(at,cents,items,slip,summary) VALUES(?,?,?,?,?)", iso(kit.now()), cart.total(),
                 len(items), "approved", "; ".join(f"{i['quantity']} × {i['title']}" for i in items)[:500])
        cart.run("DELETE FROM cart")
        return answer(done)

    @server.tool(annotations=READS, structured_output=False)
    @plain_errors
    async def past_orders() -> CallToolResult:
        """What was approved in the last 90 days."""
        with cart._lock:
            rows = cart._db.execute("SELECT at,cents,summary FROM orders WHERE at>=? ORDER BY at DESC",
                                    (iso(kit.now() - timedelta(days=90)),)).fetchall()
        return answer([{"when": r["at"][:10], "at_most": r["cents"] / 100, "what": r["summary"]} for r in rows]
                      or "Nothing was approved in the last 90 days.")

    return server
