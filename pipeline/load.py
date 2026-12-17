"""Membaca CSV Summit Gym (format *_clean.csv; *_raw.csv didukung sebisanya)."""

from pathlib import Path

import pandas as pd

TABEL = ["membership", "riwayat_membership", "kunjungan", "paket", "transaksi"]
KOLOM_TANGGAL = {
    "membership": ["tanggal_daftar"],
    "riwayat_membership": ["tanggal_mulai", "tanggal_akhir"],
    "kunjungan": ["tanggal_kunjungan"],
    "transaksi": ["tanggal_transaksi"],
}
KOLOM_STRING = {"no_telp", "nomor_kartu", "nomor_loker", "kode_transaksi"}


def cari_file(data_dir: Path, nama: str) -> Path:
    """Cari file tabel: {nama}_clean.csv, {nama}_clean_v2.csv (atau versi lain), _raw.csv, .csv."""
    for akhiran in ("_clean.csv", "_raw.csv", ".csv"):
        p = data_dir / f"{nama}{akhiran}"
        if p.exists():
            return p
    versi = sorted(data_dir.glob(f"{nama}_clean_v*.csv"))
    if versi:
        return versi[-1]  # versi terbaru
    raise FileNotFoundError(f"File tabel '{nama}' tidak ditemukan di {data_dir}")


def parse_tanggal(s: pd.Series) -> pd.Series:
    """ISO yyyy-mm-dd (format clean); fallback dd/mm/yyyy (format raw)."""
    iso = pd.to_datetime(s, format="ISO8601", errors="coerce")
    if iso.notna().sum() >= s.notna().sum():
        return iso
    return pd.to_datetime(s, dayfirst=True, errors="coerce")


def baca_csv(path: Path) -> pd.DataFrame:
    # sep=None: pandas mendeteksi pemisah (',' atau ';') per file.
    # utf-8-sig: file hasil ekspor Excel diawali BOM; tanpa ini kolom pertama terbaca "\ufeffid_...".
    df = pd.read_csv(
        path, sep=None, engine="python", encoding="utf-8-sig", dtype={k: str for k in KOLOM_STRING}
    )
    df.columns = [c.strip().lower() for c in df.columns]
    return df


def load_tables(data_dir: str | Path, tabel: list[str] | None = None) -> dict[str, pd.DataFrame]:
    data_dir = Path(data_dir)
    hasil = {}
    for nama in tabel or TABEL:
        df = baca_csv(cari_file(data_dir, nama))
        for kolom in KOLOM_TANGGAL.get(nama, []):
            df[kolom] = parse_tanggal(df[kolom])
            if nama != "transaksi":
                df[kolom] = df[kolom].dt.normalize()
        hasil[nama] = df
    return hasil
