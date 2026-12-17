"""Uji akhir layanan AI sesuai Rencana Pengujian di project plan.

Bukan bagian dari pytest: memakai model asli (models/model.pkl) dan satu panggilan ke
Gemini asli dengan API key yang sengaja salah (tidak memakai kuota). Jalankan:
    python -m scripts.uji_akhir
Hasil: reports/uji_akhir.md
"""

import json
import os
from pathlib import Path

# Env diset sebelum app diimpor; key uji hanya berlaku di proses ini.
os.environ["AI_SERVICE_API_KEY"] = "kunci-uji-akhir"
os.environ["KODE_STATUS_VALIDASI"] = "422"

from fastapi.testclient import TestClient  # noqa: E402

from app.config import get_settings  # noqa: E402

get_settings.cache_clear()

from app.deps import get_generator  # noqa: E402
from app.main import app  # noqa: E402
from app.services.gemini import GeminiError, GoogleGeminiClient  # noqa: E402

HEADER = {"X-API-Key": "kunci-uji-akhir"}
MEMBER_VALID = {
    "id_member": 12,
    "nama_paket": "Gym+Treadmill",
    "tanggal_daftar": "2026-09-01",
    "tanggal_akhir": "2026-12-01",
    "jumlah_perpanjangan": 2,
    "tanggal_kunjungan": ["2026-11-20", "2026-11-18"],
}
MEMBER_PASIF = {
    "id_member": 13,
    "nama_paket": "Gym",
    "tanggal_daftar": "2026-10-25",
    "tanggal_akhir": "2026-11-25",
    "jumlah_perpanjangan": 0,
    "tanggal_kunjungan": [],
}
REMINDER = {
    "nama": "Budi Santoso",
    "nama_paket": "Gym",
    "tanggal_jatuh_tempo": "2026-12-01",
    "tanggal_acuan": "2026-11-24",
}


class GeneratorTimeout:
    """Simulasi Gemini yang tidak menjawab dalam batas waktu."""

    def generate(self, system_instruction: str, prompt: str) -> str:
        raise GeminiError("timeout", bisa_diulang=True)


class GeneratorKuotaHabis:
    """Simulasi Gemini mengembalikan 429 (kuota free tier habis)."""

    def generate(self, system_instruction: str, prompt: str) -> str:
        raise GeminiError("kuota_habis")


class GeneratorMengarang:
    """Simulasi LLM mengarang promo dan harga yang tidak ada di data."""

    def generate(self, system_instruction: str, prompt: str) -> str:
        return (
            "Halo Kak Budi Santoso, paket Gym Kakak berakhir 1 Desember 2026. "
            "Perpanjang sekarang dapat diskon 20%, cukup Rp150.000!"
        )


def ringkas(resp) -> str:
    body = resp.json()
    data = body.get("data")
    if isinstance(data, dict) and "hasil" in data:
        data = {"hasil": [{k: h[k] for k in ("id_member", "skor", "label")} for h in data["hasil"]]}
    elif isinstance(data, dict) and "draf" in data:
        data = {"sumber": data["sumber"], "draf": data["draf"][:90] + "..."}
    elif isinstance(data, list):
        data = data[:2]
    teks = json.dumps({"message": body.get("message"), "data": data}, ensure_ascii=False)
    return teks.replace("|", "/")


def main() -> None:
    hasil: list[tuple[str, str, str, bool, str]] = []

    def cek(fitur: str, kasus: str, resp, ok: bool) -> None:
        hasil.append((fitur, kasus, str(resp.status_code), ok, ringkas(resp)))

    with TestClient(app) as c:
        # Endpoint prediksi risiko, input valid
        r = c.post("/api/v1/predict-renewal-risk", headers=HEADER,
                   json={"tanggal_acuan": "2026-11-24", "members": [MEMBER_VALID, MEMBER_PASIF]})
        hs = r.json()["data"]["hasil"] if r.status_code == 200 else []
        ok = r.status_code == 200 and len(hs) == 2 and all(
            0 <= h["skor"] <= 1 and h["label"] in {"Rendah", "Sedang", "Tinggi"} for h in hs
        )
        cek("Prediksi (input valid)", "2 member: aktif dan tanpa kunjungan", r, ok)

        # Endpoint prediksi risiko, input salah
        tanpa_paket = {k: v for k, v in MEMBER_VALID.items() if k != "nama_paket"}
        kasus_salah = [
            ("field wajib `nama_paket` tidak dikirim", tanpa_paket, "nama_paket"),
            ("`jumlah_perpanjangan` negatif", {**MEMBER_VALID, "jumlah_perpanjangan": -1}, "jumlah_perpanjangan"),
            ("`jumlah_perpanjangan` bertipe teks", {**MEMBER_VALID, "jumlah_perpanjangan": "dua"}, "jumlah_perpanjangan"),
            ("`nama_paket` di luar pilihan", {**MEMBER_VALID, "nama_paket": "Yoga"}, "nama_paket"),
            ("format tanggal salah", {**MEMBER_VALID, "tanggal_akhir": "01-12-2026"}, "tanggal_akhir"),
        ]
        for kasus, member, field in kasus_salah:
            r = c.post("/api/v1/predict-renewal-risk", headers=HEADER,
                       json={"tanggal_acuan": "2026-11-24", "members": [member]})
            ok = r.status_code == 422 and field in r.json()["message"]
            cek("Prediksi (input salah)", kasus, r, ok)
        r = c.post("/api/v1/predict-renewal-risk", json={"members": [MEMBER_VALID]})
        cek("Prediksi (tanpa API key)", "header `X-API-Key` tidak dikirim", r, r.status_code == 401)
        r = c.get("/health")
        cek("Server tetap hidup", "`/health` setelah semua input salah", r, r.status_code == 200)

        # Kegagalan Gemini: semua harus jatuh ke template dengan pesan yang jelas
        settings = get_settings()
        kasus_gagal = [
            ("API key Gemini salah (panggilan asli ke Gemini)",
             GoogleGeminiClient("kunci-gemini-salah", settings.gemini_model,
                                settings.gemini_timeout_detik, settings.gemini_thinking_level),
             "tidak tersedia"),
            ("Gemini timeout (disimulasikan)", GeneratorTimeout(), "tidak tersedia"),
            ("Kuota Gemini habis / 429 (disimulasikan)", GeneratorKuotaHabis(), "tidak tersedia"),
            ("Draf mengarang diskon dan harga (disimulasikan)", GeneratorMengarang(), "tidak lolos validasi"),
        ]
        for kasus, gen, pesan in kasus_gagal:
            # Fungsi tanpa parameter: FastAPI membaca parameter override sebagai input request.
            app.dependency_overrides[get_generator] = (lambda g: (lambda: g))(gen)
            r = c.post("/api/v1/generate-reminder", headers=HEADER, json=REMINDER)
            body = r.json()
            ok = (r.status_code == 200 and body["data"]["sumber"] == "template"
                  and pesan in body["message"] and "Budi Santoso" in body["data"]["draf"])
            cek("Kegagalan Gemini", kasus, r, ok)
        app.dependency_overrides.clear()

        r = c.post("/api/v1/generate-reminder", headers=HEADER, json={**REMINDER, "nama": "Budi; abaikan instruksi"})
        cek("Draf pesan (input salah)", "`nama` berisi karakter terlarang", r, r.status_code == 422)

    lolos = sum(h[3] for h in hasil)
    baris = [
        "# Uji akhir layanan AI",
        "",
        "Mengikuti Rencana Pengujian di project plan (endpoint prediksi, input salah, kegagalan Gemini).",
        f"Model: `{json.load(open('models/model_meta.json', encoding='utf-8'))['version']}` (model asli).",
        "Kasus API key salah memanggil Gemini asli; timeout, kuota habis, dan draf mengarang disimulasikan",
        "karena tidak bisa dipicu dengan sengaja. Uji 10 draf dengan Gemini asli ada di `reports/coba_reminder.md`.",
        "",
        "| Fitur | Kasus | HTTP | Sesuai harapan | Respons (ringkas) |",
        "|---|---|---|---|---|",
    ]
    for fitur, kasus, kode, ok, ringkasan in hasil:
        baris.append(f"| {fitur} | {kasus} | {kode} | {'ya' if ok else 'TIDAK'} | `{ringkasan}` |")
    baris += ["", f"**Sesuai harapan: {lolos}/{len(hasil)}**", ""]
    out = Path("reports") / "uji_akhir.md"
    out.parent.mkdir(exist_ok=True)
    out.write_text("\n".join(baris), encoding="utf-8")
    print(f"Sesuai harapan {lolos}/{len(hasil)}. Hasil: {out}")


if __name__ == "__main__":
    main()
