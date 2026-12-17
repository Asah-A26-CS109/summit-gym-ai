"""Pemanggilan Gemini dengan timeout, satu kali coba ulang, validasi, dan fallback template."""

import logging
from dataclasses import dataclass
from datetime import date
from typing import Literal, Protocol

from app.config import Settings
from app.services.prompt import SYSTEM_INSTRUCTION, build_prompt
from app.services.templates import template_pengingat
from app.services.validator import validasi_draf

logger = logging.getLogger(__name__)

PESAN_AI_TIDAK_TERSEDIA = "Layanan AI sedang tidak tersedia, memakai template standar"
PESAN_DRAF_TIDAK_LOLOS = "Draf AI tidak lolos validasi, memakai template standar"
PESAN_SUKSES = "Draf pesan berhasil dibuat"
BATAS_MINIMAL_TIMEOUT_DETIK = 10.0


class GeminiError(Exception):
    """Kegagalan pemanggilan Gemini. `bisa_diulang` True untuk timeout/5xx."""

    def __init__(self, alasan: str, bisa_diulang: bool = False):
        super().__init__(alasan)
        self.alasan = alasan
        self.bisa_diulang = bisa_diulang


class TextGenerator(Protocol):
    def generate(self, system_instruction: str, prompt: str) -> str: ...


class GoogleGeminiClient:
    """Implementasi asli memakai SDK google-genai. Tidak dipakai di pytest."""

    def __init__(self, api_key: str, model: str, timeout_detik: float, thinking_level: str = "low"):
        from google import genai
        from google.genai import types

        self._types = types
        self._model = model
        self._thinking = (
            types.ThinkingConfig(thinking_level=thinking_level.upper()) if thinking_level else None
        )
        self._client = genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(
                # milidetik; Gemini menolak deadline < 10 detik (HTTP 400 "deadline too short")
                timeout=int(max(timeout_detik, BATAS_MINIMAL_TIMEOUT_DETIK) * 1000),
                # Retry bawaan SDK dimatikan: SDK juga mengulang 429 (kuota habis) dengan jeda,
                # padahal kita ingin langsung jatuh ke template. Coba ulang diatur di buat_draf().
                retry_options=types.HttpRetryOptions(attempts=1),
            ),
        )

    def generate(self, system_instruction: str, prompt: str) -> str:
        import httpx
        from google.genai import errors

        try:
            resp = self._client.models.generate_content(
                model=self._model,
                contents=prompt,
                config=self._types.GenerateContentConfig(
                    system_instruction=system_instruction,
                    temperature=0.4,
                    # Token "thinking" ikut dihitung di batas ini, jadi beri ruang lebih.
                    # Panjang draf tetap dibatasi validator (maks 500 karakter).
                    max_output_tokens=1024,
                    thinking_config=self._thinking,
                ),
            )
        except httpx.TimeoutException as e:
            raise GeminiError("timeout", bisa_diulang=True) from e
        except errors.ServerError as e:
            raise GeminiError(f"server_error_{e.code}", bisa_diulang=True) from e
        except errors.ClientError as e:
            alasan = {401: "api_key_salah", 403: "api_key_salah", 429: "kuota_habis"}.get(
                e.code, f"client_error_{e.code}"
            )
            raise GeminiError(alasan) from e
        except Exception as e:  # pengaman: apa pun yang tak terduga -> fallback
            if "timeout" in type(e).__name__.lower():
                raise GeminiError("timeout", bisa_diulang=True) from e
            raise GeminiError(f"error_{type(e).__name__}") from e
        return (resp.text or "").strip()


def build_generator(settings: Settings) -> TextGenerator | None:
    if not settings.gemini_api_key:
        return None
    return GoogleGeminiClient(
        settings.gemini_api_key,
        settings.gemini_model,
        settings.gemini_timeout_detik,
        settings.gemini_thinking_level,
    )


@dataclass
class HasilDraf:
    draf: str
    sumber: Literal["gemini", "template"]
    pesan: str
    alasan_fallback: str | None = None


def _bersihkan(teks: str) -> str:
    teks = teks.strip().strip('"').strip()
    if teks.lower().startswith("pesan:"):
        teks = teks[6:].strip()
    return teks


def buat_draf(
    generator: TextGenerator | None,
    nama: str,
    nama_paket: str,
    tanggal_jatuh_tempo: date,
    sisa_hari: int,
) -> HasilDraf:
    """Coba Gemini (maks 2 percobaan untuk error sementara), fallback ke template."""

    def fallback(alasan: str, pesan: str) -> HasilDraf:
        # Log hanya alasan, tanpa data pribadi member.
        logger.warning("Fallback template: %s", alasan)
        return HasilDraf(
            template_pengingat(nama, nama_paket, tanggal_jatuh_tempo, sisa_hari),
            "template",
            pesan,
            alasan,
        )

    if generator is None:
        return fallback("gemini_tidak_dikonfigurasi", PESAN_AI_TIDAK_TERSEDIA)

    prompt = build_prompt(nama, nama_paket, tanggal_jatuh_tempo, sisa_hari)
    for percobaan in range(2):
        try:
            draf = _bersihkan(generator.generate(SYSTEM_INSTRUCTION, prompt))
            break
        except GeminiError as e:
            if e.bisa_diulang and percobaan == 0:
                continue
            return fallback(e.alasan, PESAN_AI_TIDAK_TERSEDIA)
        except Exception as e:  # generator pihak ketiga/mock yang tidak terduga
            return fallback(f"error_{type(e).__name__}", PESAN_AI_TIDAK_TERSEDIA)

    masalah = validasi_draf(draf, nama, nama_paket, tanggal_jatuh_tempo, sisa_hari)
    if masalah:
        return fallback("validasi: " + "; ".join(masalah), PESAN_DRAF_TIDAK_LOLOS)
    return HasilDraf(draf, "gemini", PESAN_SUKSES)
