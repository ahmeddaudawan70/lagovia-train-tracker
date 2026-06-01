# AI Usage Report

## Tools Used

**Claude Code (claude.ai/code)** — Used throughout the entire project for design discussion, implementation, and debugging.

---

## How AI Was Used

### Phase 1 — API Research
Prompted Claude to fetch and summarise the iRail API documentation (`https://docs.irail.be/`), extracting all relevant endpoints, response shapes, rate limits, and caching headers before writing a single line of code.

### Phase 2 — Design Decisions (collaborative discussion)
Rather than asking Claude to build immediately, every design decision was discussed and agreed upon first:
- Input validation strategy (manual route check vs. FastAPI validator)
- Error response shape and semantic HTTP codes
- Station matching strategy (substring vs. fuzzy, which fields to match against)
- Fuzzy matching library and threshold selection
- In-memory cache TTL
- Concurrency model (semaphore size, station cap, reasoning tied to iRail rate limits)
- Partial failure handling approach
- Departure window filtering logic (scheduled time, not scheduled + delay)
- Response shape (only PDF-required fields)
- pydantic-settings + `.env` for production-style config

### Phase 3 — Implementation
After all design decisions were finalised, Claude generated the full project scaffold: `config.py`, `models/`, `services/`, `routers/`, `main.py`, `README.md`, `.env.example`, `.gitignore`, `requirements.txt`.

### Phase 4 — Review & Iteration
After reviewing the generated code, several changes were made in a follow-up round:
- Changed no-station result from `404` to `200` with empty array
- Added `query`, `generated_at`, `total_departures`, `match_type` to the response
- Changed space stripping from `replace(" ", "")` to `strip()` (leading/trailing only)
- Replaced silent failure-dropping with per-station `error` flag on `StationDepartures`
- `match_stations` updated to return a `(stations, match_type)` tuple

### Phase 5 — Testing & Bug Fix
Claude launched the server and ran curl tests for all cases. One bug was caught: iRail now redirects `/stations/` to `/v1/stations` — httpx doesn't follow redirects by default. Fixed by adding `follow_redirects=True` to the `AsyncClient`.

---

## Chat Conversation

Public link: (https://drive.google.com/file/d/1qwImqTTzQyw2oaXwEEGcQtbjCSxthl3L/view?usp=drive_link)

---

## What Was Accepted As-Is

- The overall project structure (`routers/`, `services/`, `models/` split)
- The `asyncio.Semaphore` + `asyncio.gather()` concurrency pattern
- The `rapidfuzz.fuzz.WRatio` fuzzy matching implementation
- The in-memory cache with `asyncio.Lock` for safe concurrent refreshes
- The iRail single-object-vs-array edge case handling (`isinstance(x, dict)`)
- The lifespan startup cache warm-up in `main.py`

## What Was Revised

- Error on no station match: `404` → `200` with empty array (my direction)
- Space stripping: `replace(" ", "")` → `strip()` (my direction)
- Silent failure drop → per-station `error` field (my direction)
- Response envelope: added `query`, `generated_at`, `match_type`, `total_departures` (my direction)
- `follow_redirects=True` added after live testing revealed iRail redirect (caught during testing)

## What Was Rejected

- Adding `platform` to the departure object — not required by the spec, kept the response minimal
- Returning `404` for no station match — semantically incorrect since the request itself was valid
- Stripping all spaces from the query — overly aggressive, leading/trailing only is the right call
