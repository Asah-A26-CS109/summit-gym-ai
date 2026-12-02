"""Aplikasi FastAPI Summit Gym AI."""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.config import get_settings
from app.responses import ApiResponse, api_response
from app.routers import predict, reminder
from app.schemas import HealthData
from app.services.model import load_model_service

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("summit_gym_ai")


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    app.state.model_service = load_model_service(settings.model_dir)
    logger.info("Model termuat: %s", app.state.model_service.version)
    yield


app = FastAPI(
    title="Summit Gym AI",
    version="0.1.0",
    description=(
        "Layanan AI Summit Gym: prediksi risiko member tidak memperpanjang dan draf pesan "
        "pengingat. Semua respons memakai format `{success, message, data}` seperti backend "
        "Express. Endpoint `/api/v1/*` wajib header `X-API-Key`."
    ),
    lifespan=lifespan,
)


def _format_lokasi(loc: tuple) -> str:
    bagian = [str(x) for x in loc if x not in ("body", "query", "path")]
    return ".".join(bagian) or "body"


@app.exception_handler(RequestValidationError)
async def handler_validasi(request: Request, exc: RequestValidationError):
    detail = [
        {"field": _format_lokasi(e["loc"]), "pesan": e["msg"].removeprefix("Value error, ")}
        for e in exc.errors()
    ]
    pertama = detail[0] if detail else {"field": "body", "pesan": "input tidak valid"}
    pesan = f"Input tidak valid: {pertama['field']} - {pertama['pesan']}"
    return api_response(get_settings().kode_status_validasi, pesan, detail)


@app.exception_handler(StarletteHTTPException)
async def handler_http(request: Request, exc: StarletteHTTPException):
    return api_response(exc.status_code, str(exc.detail), None)


@app.exception_handler(Exception)
async def handler_umum(request: Request, exc: Exception):
    logger.exception("Error tidak tertangani di %s", request.url.path)
    return api_response(500, "Terjadi kesalahan pada server", None)


@app.get("/health", response_model=ApiResponse[HealthData], tags=["Sistem"])
def health(request: Request):
    model = request.app.state.model_service
    data = HealthData(
        status="ok",
        model_version=model.version,
        model_termuat=model.termuat,
        gemini_terkonfigurasi=bool(get_settings().gemini_api_key),
    )
    return api_response(200, "Layanan AI berjalan", data)


app.include_router(predict.router)
app.include_router(reminder.router)
