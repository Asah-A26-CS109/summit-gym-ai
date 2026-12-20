"""POST /api/v1/predict-renewal-risk"""

from fastapi import APIRouter, Depends

from app.deps import get_model_service, verifikasi_api_key
from app.responses import ApiResponse, api_response
from app.schemas import FiturMember, HasilPrediksi, PredictData, PredictRequest
from app.services.model import ModelService
from pipeline.features import build_features

router = APIRouter(prefix="/api/v1", tags=["Prediksi"], dependencies=[Depends(verifikasi_api_key)])


@router.post(
    "/predict-renewal-risk",
    response_model=ApiResponse[PredictData],
    summary="Prediksi risiko member tidak memperpanjang (1-100 member per panggilan)",
    description=(
        "Hanya untuk member aktif: kirim member dengan tanggal_akhir >= tanggal_acuan. "
        "Model dilatih pada titik 7 hari sebelum masa aktif berakhir; skor untuk member "
        "yang periodenya sudah berakhir tidak bermakna. Member seperti itu tidak ditolak "
        "agar satu member tidak menggagalkan seluruh batch, jadi penyaringan dilakukan di backend."
    ),
)
def predict_renewal_risk(
    body: PredictRequest, model: ModelService = Depends(get_model_service)
):
    fitur = [
        build_features(
            tanggal_acuan=body.tanggal_acuan,
            tanggal_daftar=m.tanggal_daftar,
            nama_paket=m.nama_paket,
            jumlah_perpanjangan=m.jumlah_perpanjangan,
            tanggal_kunjungan=m.tanggal_kunjungan,
        )
        for m in body.members
    ]
    skor = model.skor(fitur)
    hasil = [
        HasilPrediksi(
            id_member=m.id_member,
            skor=round(s, 4),
            label=model.label(s),
            fitur=FiturMember(**f),
        )
        for m, f, s in zip(body.members, fitur, skor)
    ]
    data = PredictData(model_version=model.version, tanggal_acuan=body.tanggal_acuan, hasil=hasil)
    return api_response(200, "Prediksi berhasil", data)
