# Pengujian

[Kembali ke daftar dokumentasi](README.md)

## Ringkasan

Hasil uji sesuai Rencana Pengujian di project plan:

| Fitur yang diuji | Cara menguji | Hasil |
|---|---|---|
| Evaluasi model | Model terpilih dievaluasi sekali pada data uji resmi DS (20%, 579 periode) | F1 macro 0,699, precision kelas 1 0,573, recall kelas 1 0,701, F1 weighted 0,720 ([detail](03-model-dan-evaluasi.md)) |
| Prediksi risiko, input valid | `scripts/uji_akhir.py`: 2 member (aktif dan tanpa kunjungan) | HTTP 200, skor 0-1 dan label Rendah/Sedang/Tinggi |
| Prediksi risiko, input salah | Field wajib hilang, nilai negatif, tipe salah, paket di luar pilihan, format tanggal salah, tanpa API key | HTTP 422 dengan nama field yang salah (401 tanpa key); `/health` tetap 200 |
| Draf pesan pengingat | `scripts/coba_reminder.py`: 10 member dummy, Gemini asli | 10/10 dari Gemini, 10/10 lolos validator ([detail](04-draf-pesan-gemini.md#hasil-uji)) |
| Kegagalan Gemini | `scripts/uji_akhir.py`: API key salah (panggilan asli), timeout, kuota habis, draf mengarang diskon dan harga (disimulasikan) | HTTP 200 dengan `sumber: "template"` dan pesan yang jelas |
| Deploy | `/health`, `/docs`, kedua endpoint di server SnapDeploy | Model termuat, Gemini terkonfigurasi, tanpa key 401, hasil sama dengan lokal |
| Unit dan integrasi | `pytest` (juga di GitHub Actions) | 107 tes lulus dengan data DS; 104 lulus dan 3 dilewati tanpa data |

Hasil lengkap ada di [`reports/uji_akhir.md`](../reports/uji_akhir.md) (13/13 sesuai harapan), [`reports/coba_reminder.md`](../reports/coba_reminder.md), dan [`reports/comparison.md`](../reports/comparison.md).

## Uji akhir: input salah dan kegagalan Gemini

`scripts/uji_akhir.py` memakai model asli dan tidak memakai kuota Gemini. Kasus yang diuji:

| Kasus | Hasil yang diharapkan |
|---|---|
| 2 member valid (aktif dan tanpa kunjungan) | 200, skor 0,658 (Sedang) dan 0,923 (Tinggi) |
| `nama_paket` tidak dikirim | 422, pesan menyebut `members.0.nama_paket` |
| `jumlah_perpanjangan` negatif | 422 |
| `jumlah_perpanjangan` berupa teks | 422 |
| `nama_paket` di luar pilihan | 422 |
| Format tanggal salah (`01-12-2026`) | 422, pesan "format tanggal harus yyyy-mm-dd" |
| Tanpa header `X-API-Key` | 401 |
| `/health` setelah semua input salah | 200 (server tidak crash) |
| API key Gemini salah (panggilan asli ke Gemini) | 200, template, "Layanan AI sedang tidak tersedia" |
| Gemini timeout (disimulasikan) | 200, template, "Layanan AI sedang tidak tersedia" |
| Kuota Gemini habis / 429 (disimulasikan) | 200, template, "Layanan AI sedang tidak tersedia" |
| Draf mengarang diskon dan harga (disimulasikan) | 200, template, "Draf AI tidak lolos validasi" |
| `nama` berisi karakter terlarang | 422 |

Timeout, kuota habis, dan draf mengarang disimulasikan karena tidak bisa dipicu dengan sengaja pada Gemini asli.

## Tes otomatis (pytest)

| File | Yang diuji |
|---|---|
| `tests/test_api.py` | `/health`, `/docs`, prediksi valid dan batch, input salah dan JSON rusak (422), API key (401), 404, error tak terduga (500 tanpa crash) |
| `tests/test_reminder.py` | Prompt, validator, fallback, batas timeout Gemini (client Gemini di-mock) |
| `tests/test_pipeline.py` | Label batas 7 hari, fitur dan tren kunjungan, anti-kebocoran, pengecekan kualitas data, fitur training sama dengan API |
| `tests/test_training.py` | Metrik, baseline, simpan dan muat model, kompatibilitas model lama, split resmi DS, Isolation Forest |

## Integrasi dengan backend

Repo `summit-gym-backend` memanggil kedua endpoint dari `src/services/ai/controllers/ai-controllers.js`:

- Env di backend: `AI_SERVICE_URL` (URL layanan ini) dan `AI_SERVICE_KEY`. Isi `AI_SERVICE_KEY` harus sama dengan `AI_SERVICE_API_KEY` di layanan ini.
- Prediksi dikirim per batch maksimal 100 member, dan hasilnya disimpan di kolom `risiko_ai` dan `risiko_updated_at` tabel `membership`.
- Draf pesan hanya mengirim nama, paket, dan tanggal jatuh tempo, tanpa nomor telepon atau alamat.
- Timeout backend 30 detik. Jika container sedang tidur, backend menjawab 504 "Layanan AI tidak merespons" (lihat [06-deploy.md](06-deploy.md#catatan)).
