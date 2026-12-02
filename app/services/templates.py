"""Template statis cadangan saat Gemini gagal atau output tidak lolos validasi."""

from datetime import date

from app.services.prompt import format_tanggal


def template_pengingat(nama: str, nama_paket: str, tanggal_jatuh_tempo: date, sisa_hari: int) -> str:
    tanggal = format_tanggal(tanggal_jatuh_tempo)
    if sisa_hari > 1:
        waktu = f"akan berakhir pada {tanggal} ({sisa_hari} hari lagi)"
    elif sisa_hari == 1:
        waktu = f"akan berakhir besok, {tanggal}"
    elif sisa_hari == 0:
        waktu = f"berakhir hari ini, {tanggal}"
    else:
        waktu = f"sudah berakhir pada {tanggal}"
    return (
        f"Halo Kak {nama}, kami dari Summit Gym ingin mengingatkan bahwa membership "
        f"paket {nama_paket} Kakak {waktu}. Jika ingin melanjutkan, Kakak dapat melakukan "
        "perpanjangan di meja admin. Terima kasih."
    )
