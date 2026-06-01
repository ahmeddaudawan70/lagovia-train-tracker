# Lagovia Train Tracker

A FastAPI backend that returns real-time Belgian train departures using the [iRail public API](https://docs.irail.be/).

**Track A — Backend only**

---

## Endpoint

### `GET /departures?q=<search>`

Returns all upcoming departures (within the next 15 minutes) from every station whose name contains or fuzzy-matches the query string.

#### Success — `200 OK`

```json
{
  "query": "Bru",
  "generated_at": "2026-06-01T10:30:00+00:00",
  "match_type": "substring",
  "total_departures": 3,
  "stations": [
    {
      "name": "Brussel-Centraal",
      "departures": [
        {
          "train": "IC533",
          "destination": "Antwerpen-Centraal",
          "scheduled_at": "2026-06-01T10:35:00+00:00",
          "delay_minutes": 5,
          "canceled": false
        }
      ],
      "error": null
    }
  ]
}
```

| Field | Description |
|-------|-------------|
| `query` | The original query string as received |
| `generated_at` | ISO 8601 UTC timestamp of when the response was generated |
| `match_type` | `"substring"` or `"fuzzy"` — which strategy found the stations. `null` if no stations matched |
| `total_departures` | Total count of departures across all stations |
| `stations[].error` | `null` on success; an error message string if that station's liveboard call failed |

When no stations match, returns `200` with `total_departures: 0` and an empty `stations` array rather than a `404`, since the request itself was valid.

#### Error responses

All errors follow a consistent shape:

```json
{
  "error": {
    "code": "SEMANTIC_CODE",
    "message": "Human-readable explanation."
  }
}
```

| Status | Code | Meaning |
|--------|------|---------|
| `400` | `QUERY_TOO_SHORT` | Query is fewer than 3 characters after trimming leading/trailing whitespace. Includes `min_length` and `received_length` fields. |
| `502` | `UPSTREAM_ERROR` | iRail station list fetch failed. |

---

## Install & Run

### Prerequisites

- Python 3.11+
- A virtual environment (recommended)

### Steps

```bash
# 1. Clone the repository
git clone <repo-url>
cd lagovia-train-tracker

# 2. Create and activate a virtual environment
python -m venv venv
source venv/bin/activate      # macOS / Linux
venv\Scripts\activate         # Windows

# 3. Install dependencies
pip install -r requirements.txt

# 4. Set up environment variables
cp .env.example .env
# Edit .env if you want to override any defaults
# Note: if no .env is present, pydantic-settings falls back to the
# hardcoded defaults in config.py — the server will still start, but
# creating .env from the example is the correct setup.

# 5. Run the server
uvicorn main:app --reload
```

The API is now available at `http://localhost:8000`.

**Example requests:**

```bash
curl "http://localhost:8000/departures?q=Bru"
curl "http://localhost:8000/departures?q=Antverpen"   # fuzzy match
curl "http://localhost:8000/departures?q=Br"          # returns 400
```

---

## Design Decisions

### 1. Input validation — manual check inside the route

Leading and trailing whitespace is stripped from the query before the length check, so `"  Bru  "` is treated as `"Bru"`. The check is done manually inside the route handler rather than using FastAPI's built-in `Query(min_length=3)` validator. This gives full control over the error response shape — FastAPI's validator would return its own generic `422 Unprocessable Entity` that cannot be customised.

### 2. Consistent error shape with semantic HTTP codes

Every error returns `{ "error": { "code": "...", "message": "..." } }` with an HTTP status that matches the failure type (400, 404, 502). Machine-readable `code` constants let clients branch on specific errors without parsing message strings.

### 3. Station matching — substring first, fuzzy fallback

Queries are matched against both `standardname` (e.g. `Antwerpen-Centraal`) and `name` (e.g. `Antwerp-Central`) so both Dutch/French and English speakers are covered. Substring match (case-insensitive) runs first. Only if it returns zero results does fuzzy matching run — this keeps fast, exact matches cheap while still catching typos.

### 4. Fuzzy matching — rapidfuzz WRatio, threshold 80

`rapidfuzz.fuzz.WRatio` was chosen because it combines multiple fuzzy strategies (partial ratio, token sort, token set) and picks the best score, making it robust to abbreviations, word-order differences, and typos. A threshold of 80 is tight enough to avoid garbage matches while loose enough to catch realistic misspellings like `"Antverpen"` → `Antwerpen-Centraal`.

### 5. Station list — in-memory cache, 24-hour TTL

The full station list (~600 stations) is fetched from iRail once at startup and cached in memory. The cache is refreshed if it is older than 24 hours. No external cache (Redis, etc.) is needed for this scale — the list rarely changes, and an in-process dict is simpler and faster.

### 6. Concurrency — semaphore of 5, station cap of 8

iRail allows 3 requests/second with a burst of 5. The station cap of 8 (3 base + 5 burst) ensures we never queue more requests than the API allows in a single burst. A `asyncio.Semaphore(5)` then ensures at most 5 liveboard calls fire simultaneously, respecting the burst ceiling. If 8 stations match, this results in two quick batches (5 then 3) rather than one oversized burst.

### 7. Async HTTP — httpx.AsyncClient

`httpx.AsyncClient` is used for all iRail calls. It is non-blocking and integrates natively with `asyncio.gather()`, allowing parallel liveboard calls without spawning threads.

### 8. Partial failure tolerance — per-station error flag

If one station's liveboard call fails (network error, iRail 500, etc.), the exception is caught inside `fetch_liveboard` and that station is returned with `departures: []` and an `error` string describing the failure. The response always includes all matched stations — callers can see exactly which stations succeeded and which failed. A `502` is only returned if the station list itself cannot be fetched.

### 9. Departure window — filtered on scheduled time, not scheduled + delay

The 15-minute window is applied to the `time` field from iRail (the raw scheduled Unix timestamp), not `time + delay`. A train scheduled at 10:12 but delayed 10 minutes still appears in a 10:00 query — it was scheduled within the window. The delay is reported alongside it.

### 10. Production-style configuration — pydantic-settings + .env

All tunable values (base URL, TTL, window, thresholds) are read from environment variables via `pydantic-settings`. `.env` is git-ignored; `.env.example` is committed as a template. This demonstrates production separation of config from code even though there are no secrets in this assignment.

---

## Trade-offs & Known Limitations

- **No pagination.** A query matching 8 stations with several departures each can return a large payload. Acceptable for this scope.
- **Station cap of 8 is a hard cutoff.** If a broad query matches more than 8 stations, only the first 8 (by list order for substring, by score for fuzzy) are queried. This is a deliberate trade-off to stay within iRail's rate limit.
- **Fuzzy search only activates on zero substring results.** A query like `"Bru"` will never trigger fuzzy, even if a fuzzily-similar station would have been a better match. This keeps the common path fast.
- **In-memory cache is lost on restart.** The station list is re-fetched on every cold start. For a long-running service this is fine; for a serverless deployment it would be a problem.
- **No retry logic on iRail failures.** Transient upstream errors surface as 502 immediately. Adding retries with exponential back-off would improve resilience.

---

## Time Spent

_Approximately 8 hours_ — including reading the iRail documentation, designing the API contract, implementing and testing.

---

## AI Usage

See [AI_USAGE.md](AI_USAGE.md) for the full report.
