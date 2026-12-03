"""Cek kualitas dan skema data. Gagal keras dengan pesan jelas jika data baru rusak."""

import pandas as pd

KOLOM_WAJIB = {
    "membership": {"id_membership", "id_pengunjung", "tanggal_daftar"},
    "riwayat_membership": {"id_riwayat", "id_membership", "id_paket", "tanggal_mulai", "tanggal_akhir"},
    "kunjungan": {"id_kunjungan", "id_riwayat", "tanggal_kunjungan"},
    "paket": {"id_paket", "nama_paket", "durasi", "satuan_durasi"},
}


class DataError(ValueError):
    def __init__(self, masalah: list[str]):
        self.masalah = masalah
        super().__init__("Data tidak lolos pengecekan:\n- " + "\n- ".join(masalah))


def cek_data(t: dict[str, pd.DataFrame]) -> None:
    masalah: list[str] = []

    for nama, kolom in KOLOM_WAJIB.items():
        if nama not in t:
            masalah.append(f"tabel {nama} tidak ada")
            continue
        kurang = kolom - set(t[nama].columns)
        if kurang:
            masalah.append(f"{nama}: kolom hilang {sorted(kurang)}")
    if masalah:
        raise DataError(masalah)

    m, r, k, p = t["membership"], t["riwayat_membership"], t["kunjungan"], t["paket"]

    for nama, df, kolom in [
        ("membership", m, "tanggal_daftar"),
        ("riwayat_membership", r, "tanggal_mulai"),
        ("riwayat_membership", r, "tanggal_akhir"),
        ("kunjungan", k, "tanggal_kunjungan"),
    ]:
        n = df[kolom].isna().sum()
        if n:
            masalah.append(f"{nama}.{kolom}: {n} tanggal kosong/tidak terbaca")

    for nama, df, kunci in [("membership", m, "id_membership"), ("riwayat_membership", r, "id_riwayat")]:
        if df[kunci].duplicated().any():
            masalah.append(f"{nama}.{kunci} duplikat")

    if not r["id_membership"].isin(m["id_membership"]).all():
        masalah.append("riwayat_membership.id_membership tidak ada di membership")
    if not r["id_paket"].isin(p["id_paket"]).all():
        masalah.append("riwayat_membership.id_paket tidak ada di paket")
    k_member = k[k["id_riwayat"].notna()]
    if not k_member["id_riwayat"].isin(r["id_riwayat"]).all():
        masalah.append("kunjungan.id_riwayat tidak ada di riwayat_membership")

    if (r["tanggal_akhir"] < r["tanggal_mulai"]).any():
        masalah.append("ada periode dengan tanggal_akhir < tanggal_mulai")

    rs = r.sort_values(["id_membership", "tanggal_mulai"])
    mulai_berikut = rs.groupby("id_membership")["tanggal_mulai"].shift(-1)
    n_tumpang = (mulai_berikut <= rs["tanggal_akhir"]).sum()
    if n_tumpang:
        masalah.append(f"{n_tumpang} periode tumpang tindih dengan periode berikutnya")

    j = k_member.merge(r[["id_riwayat", "tanggal_mulai", "tanggal_akhir"]], on="id_riwayat")
    di_luar = ((j["tanggal_kunjungan"] < j["tanggal_mulai"]) | (j["tanggal_kunjungan"] > j["tanggal_akhir"])).sum()
    if di_luar:
        masalah.append(f"{di_luar} kunjungan member di luar masa periodenya")

    if masalah:
        raise DataError(masalah)
