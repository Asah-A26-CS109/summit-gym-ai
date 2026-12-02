"""Konfigurasi aplikasi dari environment variable (dan file .env saat lokal)."""

from datetime import date, datetime
from functools import lru_cache
from pathlib import Path
from zoneinfo import ZoneInfo

from pydantic_settings import BaseSettings, SettingsConfigDict

ZONA_WAKTU = ZoneInfo("Asia/Jakarta")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    ai_service_api_key: str = ""
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"
    gemini_timeout_detik: float = 8.0
    model_dir: Path = Path("models")
    data_dir: Path = Path("data/raw")
    kode_status_validasi: int = 422


@lru_cache
def get_settings() -> Settings:
    return Settings()


def hari_ini() -> date:
    """Tanggal hari ini di WIB (server hosting biasanya memakai UTC)."""
    return datetime.now(ZONA_WAKTU).date()
