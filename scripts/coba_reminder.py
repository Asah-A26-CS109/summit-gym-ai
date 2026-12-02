"""Uji manual draf pesan untuk 10 member dari data sekarang ke Gemini ASLI.

Bukan bagian dari pytest (memakai kuota). Jalankan:
    python -m scripts.coba_reminder            # butuh GEMINI_API_KEY di .env
Hasil: reports/coba_reminder.md (nama member data dummy).
"""

import argparse
import random
from pathlib import Path

from app.config import get_settings
from app.services.gemini import build_generator, buat_draf
from app.services.validator import validasi_draf
from pipeline.load import baca_csv, cari_file, load_tables


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--jumlah", type=int, default=10)
    ap.add_argument("--seed", type=int, default=7)
    a = ap.parse_args(argv)

    s = get_settings()
    t = load_tables(s.data_dir, ["membership", "riwayat_membership", "paket"])
    peng = baca_csv(cari_file(Path(s.data_dir), "pengunjung"))
    r = (
        t["riwayat_membership"]
        .merge(t["paket"][["id_paket", "nama_paket"]], on="id_paket")
        .merge(t["membership"][["id_membership", "id_pengunjung"]], on="id_membership")
        .merge(peng[["id_pengunjung", "nama_pengunjung"]], on="id_pengunjung")
    )
    random.seed(a.seed)
    sampel = r.sample(n=a.jumlah, random_state=a.seed)
    generator = build_generator(s)
    if generator is None:
        print("GEMINI_API_KEY kosong: semua draf akan memakai template.")

    baris = ["# Uji manual draf pesan pengingat", "",
             f"Model: `{s.gemini_model}` · jumlah: {a.jumlah}", "",
             "| # | nama | paket | jatuh tempo | sisa | sumber | lolos | draf |", "|---|---|---|---|---|---|---|---|"]
    lolos = 0
    for i, row in enumerate(sampel.itertuples(), 1):
        sisa = random.choice([7, 5, 3, 1, 0])
        jatuh_tempo = row.tanggal_akhir.date()
        h =buat_draf(generator, row.nama_pengunjung, row.nama_paket, jatuh_tempo, sisa)
        ok = not validasi_draf(h.draf, row.nama_pengunjung, row.nama_paket, jatuh_tempo, sisa)
        lolos += ok
        alasan = f" ({h.alasan_fallback})" if h.alasan_fallback else ""
        baris.append(
            f"| {i} | {row.nama_pengunjung} | {row.nama_paket} | {jatuh_tempo} | {sisa} | "
            f"{h.sumber}{alasan} | {'ya' if ok else 'TIDAK'} | {h.draf.replace('|', '/')} |"
        )
    baris += ["", f"**Lolos validator: {lolos}/{a.jumlah}**"]
    out = Path("reports") / "coba_reminder.md"
    out.parent.mkdir(exist_ok=True)
    out.write_text("\n".join(baris), encoding="utf-8")
    print(f"Lolos {lolos}/{a.jumlah}. Hasil: {out}")


if __name__ == "__main__":
    main()
