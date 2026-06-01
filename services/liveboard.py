import asyncio
from datetime import datetime, timezone

import httpx

from config import settings
from models.departure import Departure, StationDepartures


async def fetch_liveboard(
    client: httpx.AsyncClient,
    station: dict,
    semaphore: asyncio.Semaphore,
) -> StationDepartures:
    async with semaphore:
        try:
            response = await client.get(
                f"{settings.irail_base_url}/liveboard/",
                params={
                    "id": station["id"],
                    "arrdep": "departure",
                    "format": "json",
                },
            )
            response.raise_for_status()
            data = response.json()
        except Exception as exc:
            return StationDepartures(
                name=station["standardname"],
                departures=[],
                error=f"Liveboard request failed: {exc}",
            )

    now = datetime.now(timezone.utc)
    window_end = now.timestamp() + settings.departure_window_minutes * 60

    raw_departures = data.get("departures", {}).get("departure", [])
    # iRail returns a dict instead of a list when there is only one departure
    if isinstance(raw_departures, dict):
        raw_departures = [raw_departures]

    departures = []
    for dep in raw_departures:
        scheduled_ts = int(dep["time"])
        if now.timestamp() <= scheduled_ts <= window_end:
            departures.append(
                Departure(
                    train=dep["vehicleinfo"]["shortname"],
                    destination=dep["station"],
                    scheduled_at=datetime.fromtimestamp(scheduled_ts, tz=timezone.utc).isoformat(),
                    delay_minutes=int(dep["delay"]) // 60,
                    canceled=str(dep.get("canceled", "0")) == "1",
                )
            )

    return StationDepartures(name=station["standardname"], departures=departures)


async def fetch_all_liveboards(
    client: httpx.AsyncClient,
    stations: list[dict],
) -> list[StationDepartures]:
    semaphore = asyncio.Semaphore(settings.semaphore_limit)
    tasks = [fetch_liveboard(client, station, semaphore) for station in stations]
    return list(await asyncio.gather(*tasks))
