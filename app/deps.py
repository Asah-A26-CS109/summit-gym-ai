"""Dependency FastAPI: autentikasi antar-layanan, model, dan generator Gemini."""

import secrets
from functools import lru_cache

from fastapi import Depends, HTTPException, Request
from fastapi.security import APIKeyHeader

from app.config import Settings, get_settings
from app.services.gemini import TextGenerator, build_generator
from app.services.model import ModelService

_api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


def verifikasi_api_key(
    api_key: str | None = Depends(_api_key_header),
    settings: Settings = Depends(get_settings),
) -> None:
    if not settings.ai_service_api_key:
        # Fail-closed: server tanpa kunci tidak boleh melayani endpoint AI.
        raise HTTPException(status_code=503, detail="AI_SERVICE_API_KEY belum dikonfigurasi di server")
    if not api_key or not secrets.compare_digest(api_key, settings.ai_service_api_key):
        raise HTTPException(status_code=401, detail="API key tidak valid atau tidak dikirim")


def get_model_service(request: Request) -> ModelService:
    return request.app.state.model_service


@lru_cache
def _generator_cache(
    api_key: str, model: str, timeout: float, thinking_level: str
) -> TextGenerator | None:
    return build_generator(
        Settings(
            gemini_api_key=api_key,
            gemini_model=model,
            gemini_timeout_detik=timeout,
            gemini_thinking_level=thinking_level,
        )
    )


def get_generator(settings: Settings = Depends(get_settings)) -> TextGenerator | None:
    return _generator_cache(
        settings.gemini_api_key,
        settings.gemini_model,
        settings.gemini_timeout_detik,
        settings.gemini_thinking_level,
    )
