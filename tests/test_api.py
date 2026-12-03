"""Tahap 1: kerangka API, format respons, validasi 422, autentikasi."""

import pytest

from tests.conftest import HEADER

MEMBER_VALID = {
    "id_member": 12,
    "nama_paket": "Gym+Treadmill",
    "tanggal_daftar": "2026-09-01",
    "tanggal_akhir": "2026-12-01",
    "jumlah_perpanjangan": 2,
    "tanggal_kunjungan": ["2026-11-20", "2026-11-18", "2026-10-30"],
}


def body_predict(**ubah_member):
    return {"tanggal_acuan": "2026-11-24", "members": [{**MEMBER_VALID, **ubah_member}]}


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    j = r.json()
    assert j["success"] == "true"
    assert j["data"]["status"] == "ok"


def test_docs_aktif(client):
    assert client.get("/docs").status_code == 200
    assert client.get("/openapi.json").status_code == 200


def test_predict_valid(client):
    r = client.post("/api/v1/predict-renewal-risk", json=body_predict(), headers=HEADER)
    assert r.status_code == 200
    j = r.json()
    assert j["success"] == "true"
    hasil = j["data"]["hasil"][0]
    assert hasil["id_member"] == 12
    assert 0 <= hasil["skor"] <= 1
    assert hasil["label"] in {"Rendah", "Sedang", "Tinggi"}
    assert hasil["fitur"]["kunjungan_30h"] == 3
    assert hasil["fitur"]["hari_sejak_kunjungan_terakhir"] == 4
    assert j["data"]["model_version"]


def test_predict_batch(client):
    body = {
        "tanggal_acuan": "2026-11-24",
        "members": [{**MEMBER_VALID, "id_member": i} for i in range(1, 51)],
    }
    r = client.post("/api/v1/predict-renewal-risk", json=body, headers=HEADER)
    assert r.status_code == 200
    assert len(r.json()["data"]["hasil"]) == 50


def test_predict_tanpa_acuan_pakai_hari_ini(client):
    body = {"members": [{**MEMBER_VALID, "tanggal_kunjungan": []}]}
    r = client.post("/api/v1/predict-renewal-risk", json=body, headers=HEADER)
    assert r.status_code == 200
    assert r.json()["data"]["hasil"][0]["fitur"]["belum_pernah_kunjungan"] == 1


@pytest.mark.parametrize(
    "body",
    [
        {"tanggal_acuan": "2026-11-24", "members": [{k: v for k, v in MEMBER_VALID.items() if k != "tanggal_daftar"}]},
        body_predict(jumlah_perpanjangan=-1),
        body_predict(id_member=0),
        body_predict(jumlah_perpanjangan="dua"),
        body_predict(tanggal_daftar="31-12-2026"),
        body_predict(tanggal_daftar=20260901),
        body_predict(tanggal_daftar="2026-02-30"),
        body_predict(nama_paket="Yoga"),
        body_predict(tanggal_daftar="2026-12-05"),  # setelah tanggal_akhir
        body_predict(tanggal_kunjungan=["2026-11-30"]),  # setelah tanggal_acuan
        {"tanggal_acuan": "2026-11-24", "members": []},
        {"tanggal_acuan": "2026-11-24", "members": [MEMBER_VALID] * 101},
        {},
    ],
)
def test_predict_input_salah_422(client, body):
    r = client.post("/api/v1/predict-renewal-risk", json=body, headers=HEADER)
    assert r.status_code == 422
    j = r.json()
    assert j["success"] == "false"
    assert j["message"].startswith("Input tidak valid")
    assert isinstance(j["data"], list) and j["data"][0]["field"]


def test_predict_json_rusak_422(client):
    r = client.post(
        "/api/v1/predict-renewal-risk",
        content=b"{bukan json",
        headers={**HEADER, "Content-Type": "application/json"},
    )
    assert r.status_code == 422
    assert r.json()["success"] == "false"


def test_tanpa_api_key_401(client):
    r = client.post("/api/v1/predict-renewal-risk", json=body_predict())
    assert r.status_code == 401
    assert r.json() == {
        "success": "false",
        "message": "API key tidak valid atau tidak dikirim",
        "data": None,
    }


def test_api_key_salah_401(client):
    r = client.post(
        "/api/v1/predict-renewal-risk", json=body_predict(), headers={"X-API-Key": "salah"}
    )
    assert r.status_code == 401


def test_endpoint_tidak_ada_404(client):
    r = client.get("/api/v1/tidak-ada")
    assert r.status_code == 404
    assert r.json()["success"] == "false"


def test_error_tak_terduga_500_tanpa_crash(client):
    from app.deps import get_model_service

    class Rusak:
        def skor(self, fitur):
            raise RuntimeError("boom")

    client.app.dependency_overrides[get_model_service] = lambda: Rusak()
    with_raise = client.__class__(client.app, raise_server_exceptions=False)
    r = with_raise.post("/api/v1/predict-renewal-risk", json=body_predict(), headers=HEADER)
    assert r.status_code == 500
    assert r.json()["message"] == "Terjadi kesalahan pada server"
    # server masih melayani request berikutnya
    client.app.dependency_overrides.clear()
    assert client.get("/health").status_code == 200
