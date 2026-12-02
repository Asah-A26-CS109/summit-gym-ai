"""POST /api/v1/generate-reminder"""

from fastapi import APIRouter, Depends

from app.deps import get_generator, verifikasi_api_key
from app.responses import ApiResponse, api_response
from app.schemas import ReminderData, ReminderRequest
from app.services.gemini import TextGenerator, buat_draf

router = APIRouter(prefix="/api/v1", tags=["Pesan Pengingat"], dependencies=[Depends(verifikasi_api_key)])


@router.post(
    "/generate-reminder",
    response_model=ApiResponse[ReminderData],
    summary="Buat draf pesan pengingat perpanjangan (Gemini, fallback template)",
)
def generate_reminder(
    body: ReminderRequest, generator: TextGenerator | None = Depends(get_generator)
):
    sisa_hari = (body.tanggal_jatuh_tempo - body.tanggal_acuan).days
    hasil = buat_draf(generator, body.nama, body.nama_paket, body.tanggal_jatuh_tempo, sisa_hari)
    data = ReminderData(draf=hasil.draf, sumber=hasil.sumber, sisa_hari=sisa_hari)
    return api_response(200, hasil.pesan, data)
