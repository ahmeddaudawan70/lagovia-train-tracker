import asyncio
from datetime import datetime, timedelta

import httpx
from rapidfuzz import fuzz

from config import settings

_cache: dict = {
    "stations": [],
    "fetched_at": None,
}
_cache_lock = asyncio.Lock()


async def get_stations(client: httpx.AsyncClient) -> list[dict]:
    async with _cache_lock:
        now = datetime.utcnow()
        if (
            _cache["fetched_at"] is None
            or now - _cache["fetched_at"] > timedelta(hours=settings.station_cache_ttl_hours)
        ):
            await _refresh_stations(client)
    return _cache["stations"]



async def _refresh_stations(client: httpx.AsyncClient) -> None:
    response = await client.get(
        f"{settings.irail_base_url}/stations/",
        params={"format": "json", "lang": "en"},
    )
    response.raise_for_status()
    data = response.json()
    stations = data.get("station", [])
    # iRail returns a dict instead of a list when there is only one result
    if isinstance(stations, dict):
        stations = [stations]
    _cache["stations"] = stations
    _cache["fetched_at"] = datetime.utcnow()


def match_stations(query: str, stations: list[dict]) -> tuple[list[dict], str | None]:
    q_lower = query.lower()

    matched = [
        s for s in stations
        if q_lower in s.get("standardname", "").lower()
        or q_lower in s.get("name", "").lower()
    ]

    if matched:
        return matched[: settings.max_stations], "substring"

    # Fuzzy fallback: score each station against both name fields, keep the higher score
    scored = []
    for station in stations:
        score = max(
            fuzz.WRatio(query, station.get("standardname", "")),
            fuzz.WRatio(query, station.get("name", "")),
        )
        if score >= settings.fuzzy_threshold:
            scored.append((score, station))

    scored.sort(key=lambda x: x[0], reverse=True)
    return [s for _, s in scored[: settings.max_stations]], "fuzzy" if scored else None
