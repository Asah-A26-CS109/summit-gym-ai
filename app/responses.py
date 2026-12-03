"""Format respons yang sama dengan backend Express: {success, message, data}.

Catatan: `success` sengaja berupa string "true"/"false" mengikuti
summit-gym-backend/src/utils/response.js.
"""

from typing import Any, Generic, Literal, TypeVar

from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from pydantic import BaseModel

T = TypeVar("T")


class ApiResponse(BaseModel, Generic[T]):
    success: Literal["true", "false"]
    message: str
    data: T | None = None


def api_response(status_code: int, message: str, data: Any = None) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={
            "success": "true" if status_code < 400 else "false",
            "message": message,
            "data": jsonable_encoder(data),
        },
    )
