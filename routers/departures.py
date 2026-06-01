from datetime import datetime, timezone

import httpx
from fastapi import APIRouter
from fastapi.responses import JSONResponse

from config import settings
from services.liveboard import fetch_all_liveboards
from services.stations import get_stations, match_stations

router = APIRouter()


@router.get("/departures")
async def get_departures(q: str = ""):
    stripped = q.strip()
    generated_at = datetime.now(timezone.utc).isoformat()

    if len(stripped) < 3:
        return JSONResponse(
            status_code=400,
            content={
                "error": {
                    "code": "QUERY_TOO_SHORT",
                    "message": f"Query must be at least 3 characters. Received: {len(stripped)}.",
                    "min_length": 3,
                    "received_length": len(stripped),
                }
            },
        )

    async with httpx.AsyncClient(headers={"User-Agent": settings.irail_user_agent}, follow_redirects=True) as client:
        try:
            stations = await get_stations(client)
        except Exception:
            return JSONResponse(
                status_code=502,
                content={
                    "error": {
                        "code": "UPSTREAM_ERROR",
                        "message": "Failed to fetch station list from iRail.",
                    }
                },
            )

        matched, match_type = match_stations(stripped, stations)

        if not matched:
            return {
                "query": q,
                "generated_at": generated_at,
                "match_type": None,
                "total_departures": 0,
                "stations": [],
            }

        station_departures = await fetch_all_liveboards(client, matched)

        total_departures = sum(len(sd.departures) for sd in station_departures)

        return {
            "query": q,
            "generated_at": generated_at,
            "match_type": match_type,
            "total_departures": total_departures,
            "stations": [sd.model_dump() for sd in station_departures],
        }
