"""Weather from Open-Meteo, which needs no account and no key."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Any

from mcp.server import MCPServer
from mcp.types import CallToolResult
from pydantic import Field

from ..problem import ToolProblem
from ..times import day_name
from .base import READS_OUTSIDE, Kit, answer, new_server, plain_errors

# WMO weather codes, as Open-Meteo reports them: (words, icon)
SKY = {
    0: ("clear", "sun"), 1: ("mostly clear", "sun"), 2: ("partly cloudy", "part"), 3: ("overcast", "cloud"),
    45: ("foggy", "fog"), 48: ("freezing fog", "fog"), 51: ("light drizzle", "rain"), 53: ("drizzle", "rain"),
    55: ("heavy drizzle", "rain"), 56: ("freezing drizzle", "rain"), 57: ("freezing drizzle", "rain"),
    61: ("light rain", "rain"), 63: ("rain", "rain"), 65: ("heavy rain", "rain"), 66: ("freezing rain", "rain"),
    67: ("freezing rain", "rain"), 71: ("light snow", "snow"), 73: ("snow", "snow"), 75: ("heavy snow", "snow"),
    77: ("snow grains", "snow"), 80: ("light showers", "rain"), 81: ("showers", "rain"),
    82: ("violent showers", "rain"), 85: ("snow showers", "snow"), 86: ("heavy snow showers", "snow"),
    95: ("thunderstorms", "storm"), 96: ("storms with hail", "storm"), 99: ("storms with hail", "storm"),
}


async def place(kit: Kit, name: str) -> tuple[float, float, str]:
    you = kit.cfg.you
    if not name:
        if you.latitude is None or you.longitude is None:
            raise ToolProblem("Home isn't set yet. Ask for a city, or set latitude and longitude in buddy.yaml.")
        return you.latitude, you.longitude, you.place or "Home"
    found = await kit.get_json("https://geocoding-api.open-meteo.com/v1/search",
                               params={"name": name, "count": 1, "language": "en", "format": "json"})
    if not found.get("results"):
        raise ToolProblem(f"No place called {name!r} was found.")
    hit = found["results"][0]
    return hit["latitude"], hit["longitude"], ", ".join(x for x in (hit["name"], hit.get("admin1")) if x)


async def forecast(kit: Kit, name: str = "") -> dict[str, Any]:
    lat, lon, label = await place(kit, name)
    metric = kit.cfg.you.units == "metric"
    data = await kit.get_json("https://api.open-meteo.com/v1/forecast", params={
        "latitude": lat, "longitude": lon, "timezone": "auto", "forecast_days": 5, "forecast_hours": 24,
        "current": "temperature_2m,apparent_temperature,weather_code,wind_speed_10m",
        "hourly": "temperature_2m,precipitation_probability,weather_code",
        "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max",
        "temperature_unit": "celsius" if metric else "fahrenheit", "wind_speed_unit": "kmh" if metric else "mph"})
    now, hourly, daily = data["current"], data["hourly"], data["daily"]
    today = datetime.fromisoformat(now["time"]).date()

    def sky(code: int) -> tuple[str, str]:
        return SKY.get(code, ("mixed", "cloud"))

    return {
        "place": label, "unit": "°C" if metric else "°F",
        "now": {"temperature": round(now["temperature_2m"]), "feels_like": round(now["apparent_temperature"]),
                "sky": sky(now["weather_code"])[0], "icon": sky(now["weather_code"])[1],
                "wind": f"{round(now['wind_speed_10m'])} {'km/h' if metric else 'mph'}"},
        "hours": [{"time": t[11:16], "temperature": round(temp), "rain": rain or 0} for t, temp, rain in list(
            zip(hourly["time"], hourly["temperature_2m"], hourly["precipitation_probability"], strict=True))[:13:3]],
        "days": [{"day": day_name(datetime.fromisoformat(d).date(), today), "sky": sky(c)[0], "icon": sky(c)[1],
                  "high": round(hi), "low": round(lo), "rain": rain or 0} for d, c, hi, lo, rain in zip(
            daily["time"], daily["weather_code"], daily["temperature_2m_max"], daily["temperature_2m_min"],
            daily["precipitation_probability_max"], strict=True)]}


def build(kit: Kit) -> MCPServer:
    server = new_server("weather", "Current weather and a five-day forecast.")

    @server.tool(annotations=READS_OUTSIDE, structured_output=False)
    @plain_errors
    async def weather(city: Annotated[str, Field(description="A city, or empty for home", max_length=80)] = ""
                      ) -> CallToolResult:
        """The weather now, over the next hours and for five days. Also shows it on the screen."""
        data = await forecast(kit, city.strip())
        return answer(data, view=("weather", data))

    return server
