"""Pembentukan label "tidak memperpanjang" per periode langganan.

Label 1: tidak ada periode baru dengan tanggal_mulai <= tanggal_akhir + JENDELA_LABEL hari.
Periode yang tanggal_akhir + JENDELA_LABEL melewati akhir data dikeluarkan (belum bisa diberi label).
"""

import pandas as pd

from pipeline.features import HARI_SEBELUM_JATUH_TEMPO, build_feature_frame

JENDELA_LABEL = 7


def tanggal_akhir_data(t: dict[str, pd.DataFrame]) -> pd.Timestamp:
    """Akhir data = tanggal aktivitas terakhir yang tercatat (bukan tanggal_akhir periode)."""
    kandidat = [t["kunjungan"]["tanggal_kunjungan"].max()]
    if "transaksi" in t:
        kandidat.append(t["transaksi"]["tanggal_transaksi"].max().normalize())
    return max(kandidat)


def build_periode_berlabel(
    t: dict[str, pd.DataFrame], akhir_data: pd.Timestamp | None = None
) -> pd.DataFrame:
    akhir_data = akhir_data if akhir_data is not None else tanggal_akhir_data(t)
    r = t["riwayat_membership"].merge(
        t["paket"][["id_paket", "nama_paket"]], on="id_paket", how="left"
    )
    r = r.merge(t["membership"][["id_membership", "tanggal_daftar"]], on="id_membership", how="left")
    r = r.sort_values(["id_membership", "tanggal_mulai"]).reset_index(drop=True)

    r["jumlah_perpanjangan"] = r.groupby("id_membership").cumcount()
    r["tanggal_mulai_berikut"] = r.groupby("id_membership")["tanggal_mulai"].shift(-1)
    batas = r["tanggal_akhir"] + pd.Timedelta(days=JENDELA_LABEL)
    r["label"] = (~(r["tanggal_mulai_berikut"] <= batas)).astype(int)
    r["tanggal_acuan"] = r["tanggal_akhir"] - pd.Timedelta(days=HARI_SEBELUM_JATUH_TEMPO)

    r = r[batas <= akhir_data].copy()
    return r[
        [
            "id_riwayat", "id_membership", "id_paket", "nama_paket", "tanggal_daftar",
            "tanggal_mulai", "tanggal_akhir", "tanggal_acuan", "jumlah_perpanjangan", "label",
        ]
    ].reset_index(drop=True)


def kunjungan_member(t: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Semua kunjungan member beserta id_membership-nya."""
    k = t["kunjungan"]
    k = k[k["id_riwayat"].notna()].copy()
    k["id_riwayat"] = k["id_riwayat"].astype(int)
    return k.merge(
        t["riwayat_membership"][["id_riwayat", "id_membership"]], on="id_riwayat"
    )[["id_membership", "tanggal_kunjungan"]]


def build_dataset(t: dict[str, pd.DataFrame], akhir_data: pd.Timestamp | None = None):
    """Kembalikan (periode berlabel, tabel fitur X, label y, grup id_membership)."""
    periode = build_periode_berlabel(t, akhir_data)
    X = build_feature_frame(periode, kunjungan_member(t))
    y = periode["label"].to_numpy()
    grup = periode["id_membership"].to_numpy()
    return periode, X.reset_index(drop=True), y, grup
