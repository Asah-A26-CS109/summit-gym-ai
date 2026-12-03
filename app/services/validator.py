"""Validasi draf pesan: data harus sesuai input dan tidak ada info karangan."""

import re
from datetime import date

from app.services.prompt import format_tanggal

PANJANG_MAKS = 500

KATA_TERLARANG = [
    "promo", "diskon", "discount", "potongan", "gratis", "free", "bonus", "hadiah",
    "voucher", "cashback", "harga", "biaya", "murah", "rp", "idr", "rupiah", "ribu", "juta",
]
_POLA_TERLARANG = re.compile(r"\b(" + "|".join(KATA_TERLARANG) + r")\b", re.IGNORECASE)
_POLA_UANG = re.compile(r"\b(rp|idr)\.?\s*\d", re.IGNORECASE)  # "Rp150.000" tanpa spasi
_POLA_URL =re.compile(r"(https?://|www\.|\.com\b|\.id\b|wa\.me)", re.IGNORECASE)


def _normalisasi(teks: str) -> str:
    teks = re.sub(r"\s*\+\s*", "+", teks)  # "Gym + Treadmill" -> "Gym+Treadmill"
    return " ".join(teks.split()).casefold()


def validasi_draf(
    draf: str, nama: str, nama_paket: str, tanggal_jatuh_tempo: date, sisa_hari: int
) -> list[str]:
    """Kembalikan daftar masalah; list kosong berarti draf lolos."""
    masalah: list[str] = []
    if not draf or not draf.strip():
        return ["draf kosong"]
    if len(draf) > PANJANG_MAKS:
        masalah.append(f"draf lebih dari {PANJANG_MAKS} karakter")

    teks = _normalisasi(draf)
    tanggal = format_tanggal(tanggal_jatuh_tempo)

    if _normalisasi(nama) not in teks:
        masalah.append("nama member tidak muncul")
    if _normalisasi(f"paket {nama_paket}") not in teks:
        masalah.append("nama paket tidak muncul")
    if nama_paket == "Gym" and "treadmill" in teks:
        masalah.append("menyebut paket yang salah")
    if tanggal.casefold() not in teks:
        masalah.append("tanggal jatuh tempo tidak sesuai")

    if m := _POLA_TERLARANG.search(draf):
        masalah.append(f"mengandung kata terlarang: {m.group(0)}")
    elif m := _POLA_UANG.search(draf):
        masalah.append(f"mengandung kata terlarang: {m.group(0)}")
    if "%" in draf:
        masalah.append("mengandung persentase")
    if _POLA_URL.search(draf):
        masalah.append("mengandung tautan")

    # Angka yang diizinkan hanya dari tanggal jatuh tempo dan sisa hari.
    sisa_teks = teks.replace(tanggal.casefold(), " ")
    angka = set(re.findall(r"\d+", sisa_teks))
    angka_lain = angka - {str(abs(sisa_hari))}
    if angka_lain:
        masalah.append(f"mengandung angka di luar data: {', '.join(sorted(angka_lain))}")

    return masalah
