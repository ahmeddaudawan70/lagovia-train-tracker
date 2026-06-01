# Lagovia Train Tracker

## Project Overview
FastAPI backend that returns train departures for Belgian stations 
using the iRail public API.

## Tech Stack
- Python / FastAPI
- httpx (async HTTP client)
- rapidfuzz (fuzzy matching fallback)
- pydantic-settings (config management)

## Project Structure
- routers/      → API route handlers
- services/     → business logic (stations, liveboard, matching)
- models/       → pydantic schemas

## Key Decisions
- Station list cached in memory at startup, 24h TTL
- Async parallel liveboard calls via asyncio.gather()
- Substring match first, rapidfuzz WRatio 80 as fallback
- Cap at 8 concurrent iRail calls (burst limit)
- Filter on scheduled_time, window is 15 minutes from now

## iRail Base URL
https://api.irail.be