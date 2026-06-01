from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI

from config import settings
from routers.departures import router
from services.stations import get_stations


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with httpx.AsyncClient(headers={"User-Agent": settings.irail_user_agent}, follow_redirects=True) as client:
        await get_stations(client)
    yield


app = FastAPI(title="Lagovia Train Tracker", lifespan=lifespan)
app.include_router(router)
