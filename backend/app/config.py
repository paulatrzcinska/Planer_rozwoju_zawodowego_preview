"""Konfiguracja aplikacji wczytywana ze zmiennych środowiskowych (lub pliku .env)."""

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    database_url: str = "postgresql+psycopg://planer:planer@localhost:5433/planer"
    openai_api_key: str = ""
    openai_model: str = "gpt-5.4-mini"
    # Klucz podpisu tokenów JWT. Pusty = losowy przy każdym starcie (tokeny tracą ważność
    # po restarcie serwera) — wystarczy lokalnie; na produkcji ustawić JWT_SECRET.
    jwt_secret: str = ""
    jwt_waznosc_minut: int = 60
    # Adresy frontendu, które mogą wywoływać API z przeglądarki (CORS); Vite domyślnie: 5173
    cors_origins: list[str] = ["http://localhost:5173"]
    # 13 stanowisk x 38 ofert = 494 oferty
    scraper_ofert_na_stanowisko: int = 38
    # Limit wygenerowanych ścieżek na konto w ciągu doby — ochrona kosztów API modelu
    limit_sciezek_na_dobe: int = 10

    @field_validator("database_url")
    @classmethod
    def sterownik_psycopg(cls, url: str) -> str:
        """Render podaje adres `postgresql://…`; SQLAlchemy potrzebuje wskazania sterownika psycopg 3."""
        for prefiks in ("postgresql://", "postgres://"):
            if url.startswith(prefiks):
                return "postgresql+psycopg://" + url.removeprefix(prefiks)
        return url


settings = Settings()
