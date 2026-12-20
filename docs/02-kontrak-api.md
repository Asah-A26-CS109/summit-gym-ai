# Kontrak API

[Kembali ke daftar dokumentasi](README.md)

Swagger interaktif ada di `/docs` pada server yang berjalan. Koleksi Bruno untuk mencoba semua endpoint ada di folder [`bruno/`](../bruno).

## Aturan umum

- Semua respons memakai format backend Express: `{success, message, data}`. `success` berupa string `"true"` atau `"false"`, bukan boolean.
- `/api/v1/*` wajib header `X-API-Key`. `/health` dan `/docs` tidak perlu.
- Tanpa key atau key salah: HTTP 401. Server tanpa `AI_SERVICE_API_KEY`: HTTP 503 (fail-closed).
- Input salah: HTTP 422 (bisa diganti lewat env `KODE_STATUS_VALIDASI`, misalnya 400 jika backend minta). `message` berisi field pertama yang salah, `data` berisi daftar `{field, pesan}`.
- Error tak terduga: HTTP 500 dengan pesan umum, detail hanya di log.
- Alamat `/` mengembalikan 404 karena tidak ada halaman di sana.

| Endpoint | Fungsi | Butuh key |
|---|---|---|
| `GET /health` | Status layanan, model, dan Gemini | Tidak |
| `POST /api/v1/predict-renewal-risk` | Skor dan label risiko untuk 1-100 member | Ya |
| `POST /api/v1/generate-reminder` | Draf pesan pengingat untuk satu member | Ya |

## GET /health

```json
{
  "success": "true",
  "message": "Layanan AI berjalan",
  "data": {
    "status": "ok",
    "model_version": "random_forest-20261212",
    "model_termuat": true,
    "gemini_terkonfigurasi": true
  }
}
```

`gemini_terkonfigurasi` bernilai `false` jika `GEMINI_API_KEY` kosong. Draf pesan tetap jalan memakai template.

## POST /api/v1/predict-renewal-risk

Menerima 1-100 member per panggilan. `tanggal_acuan` opsional (default hari ini WIB).

> **Cakupan prediksi: hanya member aktif.** Model dilatih untuk menilai periode yang **belum berakhir**, dengan titik prediksi 7 hari sebelum `tanggal_akhir` (lihat [01-masalah-dan-definisi.md](01-masalah-dan-definisi.md)). Kirim hanya member dengan `tanggal_akhir >= tanggal_acuan`. Hasil paling sesuai untuk member yang jatuh temponya dalam sekitar 14 hari.
>
> Layanan ini **tidak menolak** member yang sudah berakhir, supaya satu member tidak membuat seluruh batch gagal (422). Skor untuk member seperti itu tidak bermakna: periodenya sudah lewat, jadi member tersebut memang sudah tidak memperpanjang. Penyaringan dilakukan di pemanggil (backend), dan frontend sebaiknya tidak menampilkan label risiko untuk member berstatus kedaluwarsa.
>
> Fitur dihitung dari kunjungan 60 hari sebelum `tanggal_acuan`. Jika data kunjungan tidak berada di dalam periode membership, hampir semua member akan terbaca tanpa kunjungan dan berlabel Tinggi.

Request:

```json
{
  "tanggal_acuan": "2026-11-24",
  "members": [
    {
      "id_member": 12,
      "nama_paket": "Gym+Treadmill",
      "tanggal_daftar": "2026-09-01",
      "tanggal_akhir": "2026-12-01",
      "jumlah_perpanjangan": 2,
      "tanggal_kunjungan": ["2026-11-20", "2026-11-18"]
    }
  ]
}
```

Response (hasil asli model untuk request di atas):

```json
{
  "success": "true",
  "message": "Prediksi berhasil",
  "data": {
    "model_version": "random_forest-20261212",
    "tanggal_acuan": "2026-11-24",
    "hasil": [
      {
        "id_member": 12,
        "skor": 0.6579,
        "label": "Sedang",
        "fitur": {
          "kunjungan_30h": 2,
          "hari_sejak_kunjungan_terakhir": 4,
          "belum_pernah_kunjungan": 0,
          "lama_member_hari": 84,
          "jumlah_perpanjangan": 2,
          "frekuensi_10h_terakhir": 1.4,
          "tren_kunjungan": 1.4,
          "nama_paket": "Gym+Treadmill"
        }
      }
    ]
  }
}
```

`fitur` dikembalikan supaya admin atau backend bisa melihat alasan di balik skor (arti tiap fitur ada di [01-masalah-dan-definisi.md](01-masalah-dan-definisi.md#fitur)).

Validasi:

- `nama_paket` hanya `Gym` atau `Gym+Treadmill`.
- Tanggal berformat `yyyy-mm-dd`.
- `tanggal_daftar <= tanggal_akhir`.
- `tanggal_daftar` dan tanggal kunjungan tidak setelah `tanggal_acuan`.
- `jumlah_perpanjangan >= 0`.

Contoh 422:

```json
{
  "success": "false",
  "message": "Input tidak valid: members.0.nama_paket - Input should be 'Gym' or 'Gym+Treadmill'",
  "data": [
    { "field": "members.0.nama_paket", "pesan": "Input should be 'Gym' or 'Gym+Treadmill'" }
  ]
}
```

## POST /api/v1/generate-reminder

Request:

```json
{
  "nama": "Budi Santoso",
  "nama_paket": "Gym",
  "tanggal_jatuh_tempo": "2026-12-01",
  "tanggal_acuan": "2026-11-24"
}
```

Response:

```json
{
  "success": "true",
  "message": "Draf pesan berhasil dibuat",
  "data": {
    "draf": "Halo Kak Budi Santoso! Mau mengingatkan, membership paket Gym Kakak di Summit Gym akan berakhir pada 1 Desember 2026, yaitu 7 hari lagi. Kalau mau lanjut latihan, Kakak bisa perpanjang langsung di meja admin ya. Semangat terus! 💪",
    "sumber": "gemini",
    "sisa_hari": 7
  }
}
```

Fallback (Gemini gagal, timeout, kuota habis, key salah, atau draf tidak lolos validator) tetap HTTP 200 dengan `sumber: "template"`:

```json
{
  "success": "true",
  "message": "Layanan AI sedang tidak tersedia, memakai template standar",
  "data": { "draf": "Halo Kak Budi Santoso, kami dari Summit Gym ...", "sumber": "template", "sisa_hari": 7 }
}
```

Jika Gemini menjawab tetapi draf tidak lolos validator, `message` adalah "Draf AI tidak lolos validasi, memakai template standar". Cara kerja prompt, validator, dan fallback ada di [04-draf-pesan-gemini.md](04-draf-pesan-gemini.md).

Validasi:

- `nama` hanya boleh huruf, spasi, titik, apostrof, tanda hubung, maksimal 100 karakter.
- `tanggal_jatuh_tempo` harus antara 30 hari lalu dan 60 hari ke depan dari `tanggal_acuan`.
