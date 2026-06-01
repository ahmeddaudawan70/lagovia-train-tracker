from pydantic import BaseModel


class Departure(BaseModel):
    train: str
    destination: str
    scheduled_at: str
    delay_minutes: int
    canceled: bool


class StationDepartures(BaseModel):
    name: str
    departures: list[Departure]
    error: str | None = None


class DeparturesResponse(BaseModel):
    stations: list[StationDepartures]
