# Draf pesan pengingat (Gemini)

[Kembali ke daftar dokumentasi](README.md)

Admin menekan tombol pada member yang mendekati jatuh tempo, lalu backend memanggil `POST /api/v1/generate-reminder` dan menampilkan draf yang siap disalin. Alurnya:

```
data member -> prompt -> Gemini -> validator -> draf Gemini
                            |           |
                       gagal/timeout   tidak lolos
                            v           v
                         template pesan standar
```

Draf selalu kembali, baik dari Gemini maupun template, jadi admin tidak pernah mendapat halaman kosong.

## Prompt

File: [`app/services/prompt.py`](../app/services/prompt.py).

- Tanggal diformat di Python ("1 Desember 2026") dan `sisa_hari` dihitung di server. Gemini tidak menghitung apa pun.
- Instruksi sistem: gaya sopan dan santai, 2-4 kalimat, sapaan "Kak" + nama lengkap.
- Dilarang menyebut promo, diskon, harga, nominal, persentase, jam buka, alamat, nomor telepon, atau tautan, dan dilarang menulis angka selain tanggal dan sisa hari.
- Hanya boleh memakai isi blok DATA MEMBER. Data member ada di blok terpisah dan diperlakukan sebagai data, bukan instruksi.
- Ada beberapa contoh few-shot supaya gaya bahasanya konsisten.
- Field `nama` divalidasi polanya di API untuk menahan prompt injection.

## Pengaturan Gemini

File: [`app/services/gemini.py`](../app/services/gemini.py).

| Pengaturan | Nilai | Alasan |
|---|---|---|
| Model | env `GEMINI_MODEL`, default `gemini-3.5-flash-lite` | Cepat dan murah untuk teks pendek |
| `thinking_level` | `low` | Tugasnya sederhana |
| Timeout | 10 detik (env `GEMINI_TIMEOUT_DETIK`) | Gemini menolak batas waktu di bawah 10 detik dengan HTTP 400, jadi nilai lebih kecil otomatis dinaikkan ke 10 |
| Coba ulang | 1 kali, hanya untuk timeout atau error server | Retry bawaan SDK dimatikan karena SDK juga mengulang 429; kuota habis langsung ke template |
| `temperature` | 0,4 | Bervariasi sedikit tapi tetap patuh |
| `max_output_tokens` | 1024 | Token thinking ikut terhitung |

## Validator

File: [`app/services/validator.py`](../app/services/validator.py). Draf dari Gemini hanya dipakai jika lolos semua pemeriksaan:

- Nama, frasa "paket <nama paket>", dan tanggal jatuh tempo terformat muncul persis (tidak peka huruf besar/kecil).
- Paket Gym tidak menyebut treadmill.
- Tidak ada kata terlarang (promo, diskon, gratis, potongan, cashback, harga, biaya, Rp, dan sejenisnya), persentase, atau tautan.
- Tidak ada angka selain tanggal jatuh tempo dan sisa hari.
- Panjang maksimal 500 karakter.

## Fallback ke template

File: [`app/services/templates.py`](../app/services/templates.py). Template statis dipakai jika:

| Kondisi | `message` di respons |
|---|---|
| `GEMINI_API_KEY` kosong | Layanan AI sedang tidak tersedia, memakai template standar |
| Timeout atau error server (setelah 1 kali coba ulang) | sama |
| Kuota habis (429) | sama |
| API key salah (401/403) | sama |
| Draf tidak lolos validator | Draf AI tidak lolos validasi, memakai template standar |

Semua tetap HTTP 200 dengan `sumber: "template"`. Alasan fallback dicatat di log tanpa data pribadi member.

## Hasil uji

[`scripts/coba_reminder.py`](../scripts/coba_reminder.py) menghasilkan draf untuk 10 member dummy dengan paket, tanggal jatuh tempo, dan sisa hari (0, 1, 3, 5, 7) yang berbeda. Hasil 17 Des 2026 ([`reports/coba_reminder.md`](../reports/coba_reminder.md)):

- **10/10 draf dibuat oleh Gemini asli** (`gemini-3.5-flash-lite`), tidak ada yang jatuh ke template.
- **10/10 lolos validator**: nama, paket, dan tanggal sesuai data, tanpa promo, harga, atau tautan.
- Draf memakai emoji (💪, 😊), yang diizinkan validator.

Contoh draf (sisa 0 hari):

> Halo Kak Nadia Putri, masa aktif membership paket Gym Kakak di Summit Gym berakhir hari ini, 22 Maret 2026. Kalau mau lanjut latihan, Kakak bisa langsung perpanjang di meja admin ya. Ditunggu kedatangannya! 😊

Kegagalan Gemini (API key salah, timeout, kuota habis, draf mengarang diskon) diuji di [07-pengujian.md](07-pengujian.md).
