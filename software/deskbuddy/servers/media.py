"""Pictures, videos, music and web search."""

from __future__ import annotations

import html
import re
from typing import Annotated, Any, Literal

from mcp.server import MCPServer
from mcp.types import CallToolResult
from pydantic import Field

from ..problem import ToolProblem
from .base import READS_OUTSIDE, Kit, answer, new_server, plain_errors

YOUTUBE_ID = re.compile(r"(?:youtu\.be/|[?&]v=|/embed/|/shorts/|/live/)([\w-]{11})(?![\w-])")


class Library:
    """Music from Jellyfin."""

    def __init__(self, kit: Kit) -> None:
        self._kit = kit
        self._url = kit.cfg.servers.media.jellyfin_url.rstrip("/")
        self._user = ""

    async def ask(self, path: str, **params: Any) -> Any:
        key = self._kit.secrets.get("JELLYFIN_KEY")
        if not self._url or not key:
            raise ToolProblem("Jellyfin isn't connected yet: it needs jellyfin_url in buddy.yaml and JELLYFIN_KEY in "
                              "secrets/media.env.")
        return await self._kit.get_json(self._url + path, params=params,
                                        headers={"Authorization": f'MediaBrowser Token="{key}"'})

    async def user(self) -> str:
        if not self._user:
            users, wanted = await self.ask("/Users"), self._kit.secrets.get("JELLYFIN_USER").lower()
            match = next((u for u in users if u["Name"].lower() == wanted), users[0] if users else None)
            if match is None:
                raise ToolProblem("Jellyfin has no users.")
            self._user = match["Id"]
        return self._user

    async def songs(self, search: str, kind: str) -> tuple[str, list[dict[str, Any]]]:
        user = await self.user()
        types = {"any": "Playlist,MusicAlbum,MusicArtist,Audio", "song": "Audio", "album": "MusicAlbum",
                 "artist": "MusicArtist", "playlist": "Playlist"}[kind]
        found = (await self.ask("/Items", userId=user, searchTerm=search, includeItemTypes=types, recursive="true",
                                limit=20))["Items"]
        if not found:
            raise ToolProblem(f"Nothing in the music library matches {search!r}.")
        best = next((i for i in found if i["Name"].lower() == search.lower()), found[0])
        more: dict[str, Any] = {"userId": user, "limit": 200}
        audio = {**more, "includeItemTypes": "Audio", "recursive": "true"}
        if best["Type"] == "Audio":
            tracks = [i for i in found if i["Type"] == "Audio"]
        elif best["Type"] == "Playlist":
            tracks = (await self.ask(f"/Playlists/{best['Id']}/Items", **more))["Items"]
        elif best["Type"] == "MusicArtist":
            tracks = (await self.ask("/Items", artistIds=best["Id"], sortBy="Random", **audio))["Items"]
        else:
            tracks = (await self.ask("/Items", parentId=best["Id"], sortBy="ParentIndexNumber,IndexNumber",
                                     **audio))["Items"]
        if not tracks:
            raise ToolProblem(f"{best['Name']} has no songs in it.")
        return best["Name"], [{"id": t["Id"], "title": t["Name"], "artist": ", ".join(t.get("Artists", [])),
                               "art": t.get("AlbumId") or t["Id"],
                               "seconds": round(t.get("RunTimeTicks", 0) / 1e7)} for t in tracks]


def build(kit: Kit) -> MCPServer:
    cfg = kit.cfg.servers.media
    server = new_server("media", "Finds pictures, videos and music, and searches the web through the homelab.")
    library = Library(kit)

    @server.tool(annotations=READS_OUTSIDE, structured_output=False)
    @plain_errors
    async def show_pictures(search: Annotated[str, Field(min_length=1, max_length=100)],
                            count: Annotated[int, Field(ge=1, le=8)] = 4) -> CallToolResult:
        """Find freely licensed photos and show them on the screen. A few plain words, in English, work best."""
        data = await kit.get_json("https://api.openverse.org/v1/images/",
                                  params={"q": search, "page_size": count, "mature": "false"})
        photos = [{"image": r["thumbnail"] or r["url"], "title": r.get("title") or search, "credit": " · ".join(
            x for x in (r.get("creator"), f"{r.get('license', '')} {r.get('license_version') or ''}".strip().upper())
            if x)} for r in data.get("results", [])]
        if not photos:
            raise ToolProblem(f"No free photos of {search!r} were found.")
        return answer({"showing": [p["title"] for p in photos]}, view=("photos", {"title": search, "photos": photos}),
                      outside="picture titles")

    @server.tool(annotations=READS_OUTSIDE, structured_output=False)
    @plain_errors
    async def play_video(search_or_address: Annotated[str, Field(min_length=1, max_length=300, description=(
            "Words to search YouTube for, or a YouTube address"))]) -> CallToolResult:
        """Play a YouTube video on the screen. Say nothing afterwards."""
        match = YOUTUBE_ID.search(search_or_address)
        if match:
            video, title = match[1], ""
        else:
            key = kit.secrets.get("YOUTUBE_KEY")
            if not key:
                raise ToolProblem("Searching YouTube needs YOUTUBE_KEY in secrets/media.env. An address works without "
                                  "it: find one with a web search and pass that.")
            data = await kit.get_json("https://www.googleapis.com/youtube/v3/search", params={
                "part": "snippet", "q": search_or_address, "type": "video", "videoEmbeddable": "true",
                "maxResults": 1, "safeSearch": "moderate", "key": key})
            if not data.get("items"):
                raise ToolProblem(f"No video was found for {search_or_address!r}.")
            video = data["items"][0]["id"]["videoId"]
            title = html.unescape(data["items"][0]["snippet"]["title"])
        if not re.fullmatch(r"[\w-]{11}", video):
            raise ToolProblem("That isn't a YouTube video.")
        return answer(f"Playing {title or 'the video'}.", view=("video", {"id": video, "title": title}),
                      outside="a video title" if title else "")

    if cfg.jellyfin_url:
        @server.tool(annotations=READS_OUTSIDE, structured_output=False)
        @plain_errors
        async def play_music(search: Annotated[str, Field(min_length=1, max_length=100)],
                             kind: Literal["any", "song", "album", "artist", "playlist"] = "any",
                             shuffle: bool = False) -> CallToolResult:
            """Play music from the home library: a song, an album, an artist or a playlist."""
            name, tracks = await library.songs(search, kind)
            return answer(f"Playing {name} ({len(tracks)} songs). Say at most a few words.",
                          view=("music", {"name": name, "tracks": tracks, "shuffle": shuffle}))

    if cfg.searxng_url:
        @server.tool(annotations=READS_OUTSIDE, structured_output=False)
        @plain_errors
        async def search_the_web(query: Annotated[str, Field(min_length=1, max_length=300)]) -> CallToolResult:
            """Search the web through the homelab's own search engine."""
            data = await kit.get_json(cfg.searxng_url.rstrip("/") + "/search",
                                      params={"q": query, "format": "json"})
            return answer([{"title": r.get("title"), "address": r.get("url"),
                            "text": re.sub(r"\s+", " ", r.get("content") or "")[:400]}
                           for r in data.get("results", [])[:8]] or "Nothing found.", outside="web search results")

    return server
