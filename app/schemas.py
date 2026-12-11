"""Skema Pydantic request/response untuk endpoint AI."""

import re
from datetime import date, timedelta
from typing import Annotated, Literal

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, field_validator, model_validator

from app.config import hari_ini
from pipeline.features import JENDELA_RIWAYAT

_POLA_ISO = re.compile(r"\d{4}-\d{2}-\d{2}")


def _harus_iso(v):
    if isinstance(v, date):
        return v
    if not isinstance(v, str) or not _POLA_ISO.fullmatch(v):
        raise ValueError("format tanggal harus yyyy-mm-dd")
    return v


# Tanggal wajib string ISO yyyy-mm-dd (angka/timestamp/format lain ditolak).
Tanggal = Annotated[date, BeforeValidator(_harus_iso)]
NamaPaket = Literal["Gym", "Gym+Treadmill"]
LabelRisiko = Literal["Rendah", "Sedang", "Tinggi"]

# Huruf (termasuk beraksen), spasi, titik, apostrof, tanda hubung.
POLA_NAMA = r"^[A-Za-zÀ-ÖØ-öø-ÿ][A-Za-zÀ-ÖØ-öø-ÿ .'\-]*$"

_CONFIG = ConfigDict(extra="ignore", str_strip_whitespace=True)


class MemberInput(BaseModel):
    model_config = _CONFIG

    id_member: int = Field(ge=1, examples=[12])
    nama_paket: NamaPaket
    tanggal_daftar: Tanggal = Field(examples=["2026-09-01"])
    tanggal_akhir: Tanggal = Field(
        description="Tanggal akhir periode aktif (inklusif)", examples=["2026-12-01"]
    )
    jumlah_perpanjangan: int = Field(
        ge=0, le=1000, description="Jumlah periode sebelum periode aktif", examples=[2]
    )
    tanggal_kunjungan: list[Tanggal] = Field(
        default_factory=list,
        max_length=500,
        description=f"Tanggal kunjungan {JENDELA_RIWAYAT} hari terakhir (boleh lebih, akan dipotong)",
        examples=[["2026-11-20", "2026-11-18"]],
    )

    @model_validator(mode="after")
    def _cek_urutan_tanggal(self):
        if self.tanggal_daftar > self.tanggal_akhir:
            raise ValueError("tanggal_daftar tidak boleh setelah tanggal_akhir")
        return self


class PredictRequest(BaseModel):
    model_config = _CONFIG

    tanggal_acuan: Tanggal | None = Field(
        default=None, description="Default: hari ini (WIB)", examples=["2026-11-24"]
    )
    members: list[MemberInput] = Field(min_length=1, max_length=100)

    @model_validator(mode="after")
    def _cek_terhadap_acuan(self):
        acuan = self.tanggal_acuan or hari_ini()
        for i, m in enumerate(self.members):
            if m.tanggal_daftar > acuan:
                raise ValueError(f"members[{i}].tanggal_daftar tidak boleh setelah tanggal_acuan")
            if any(t > acuan for t in m.tanggal_kunjungan):
                raise ValueError(f"members[{i}].tanggal_kunjungan tidak boleh setelah tanggal_acuan")
        self.tanggal_acuan = acuan
        return self


class FiturMember(BaseModel):
    kunjungan_30h: int
    hari_sejak_kunjungan_terakhir: int
    belum_pernah_kunjungan: int
    lama_member_hari: int
    jumlah_perpanjangan: int
    frekuensi_10h_terakhir: float = Field(description="Kunjungan per minggu, 10 hari terakhir")
    tren_kunjungan: float = Field(
        description="Frekuensi 10 hari terakhir dikurangi 10 hari sebelumnya (negatif = makin jarang)"
    )
    nama_paket: str


class HasilPrediksi(BaseModel):
    id_member: int
    skor: float = Field(ge=0, le=1, description="Peluang tidak memperpanjang")
    label: LabelRisiko
    fitur: FiturMember


class PredictData(BaseModel):
    model_version: str
    tanggal_acuan: date
    hasil: list[HasilPrediksi]


class ReminderRequest(BaseModel):
    model_config = _CONFIG

    nama: str = Field(min_length=1, max_length=100, pattern=POLA_NAMA, examples=["Budi Santoso"])
    nama_paket: NamaPaket
    tanggal_jatuh_tempo: Tanggal = Field(examples=["2026-12-01"])
    tanggal_acuan: Tanggal | None = Field(default=None, description="Default: hari ini (WIB)")

    @field_validator("nama")
    @classmethod
    def _rapikan_nama(cls, v: str) -> str:
        return " ".join(v.split())

    @model_validator(mode="after")
    def _cek_rentang(self):
        acuan = self.tanggal_acuan or hari_ini()
        selisih = self.tanggal_jatuh_tempo - acuan
        if not (timedelta(days=-30) <= selisih <= timedelta(days=60)):
            raise ValueError("tanggal_jatuh_tempo harus antara 30 hari lalu dan 60 hari ke depan")
        self.tanggal_acuan = acuan
        return self


class ReminderData(BaseModel):
    draf: str
    sumber: Literal["gemini", "template"]
    sisa_hari: int


class HealthData(BaseModel):
    status: str
    model_version: str
    model_termuat: bool
    gemini_terkonfigurasi: bool
