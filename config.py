from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    irail_base_url: str = "https://api.irail.be"
    irail_user_agent: str = "lagovia-train-tracker/1.0 (github.com/ahmeddaud; ahmeddaudawan70@gmail.com)"
    station_cache_ttl_hours: int = 24
    departure_window_minutes: int = 15
    max_stations: int = 8
    semaphore_limit: int = 5
    fuzzy_threshold: int = 80


settings = Settings()
