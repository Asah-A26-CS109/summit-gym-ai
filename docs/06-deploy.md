# Deploy

[Kembali ke daftar dokumentasi](README.md)

Status: **sudah di-deploy di [SnapDeploy](https://snapdeploy.dev)** (17 Des 2026, branch `main`). URL dan API key dikirim ke tim FS lewat jalur privat, bukan lewat repo.

Pengecekan setelah deploy:

- `/health` mengembalikan `"model_termuat": true` dan `"gemini_terkonfigurasi": true`.
- `/docs` bisa dibuka.
- Request tanpa `X-API-Key` ditolak 401.
- `predict-renewal-risk` memberi hasil yang sama dengan lokal.
- `generate-reminder` menghasilkan draf dengan `"sumber": "gemini"`.

## Kenapa SnapDeploy

| Platform | Masalah |
|---|---|
| Render | Sekarang meminta kartu kredit |
| Hugging Face Spaces | Docker Space berbayar |
| Vercel | Dependensi (scikit-learn, scipy, pandas) mendekati batas ukuran fungsi Python |
| **SnapDeploy** | **Free tier tanpa kartu**: 512 MB RAM, 0,25 vCPU, 100 jam aktif per bulan. Dipakai |

`render.yaml` tetap disimpan sebagai alternatif.

## Langkah deploy

Untuk deploy ulang atau deploy di akun lain:

1. Login ke SnapDeploy dengan **Sign in with GitHub**, lalu **Deploy → Connect GitHub** dan pilih repo ini, branch `main`.
   - Repo milik organisasi baru muncul setelah admin organisasi menyetujui aplikasi SnapDeploy di **Settings → Third-party access**. Alternatifnya, deploy dari fork pribadi.
2. Di **Advanced options**:
   - Biarkan Root Directory, Dockerfile Path, Build Context, dan Start Command kosong. SnapDeploy mem-build `Dockerfile` apa adanya.
   - Isi **Port** dengan `7860`, sama dengan `EXPOSE` di `Dockerfile`. Tanpa ini SnapDeploy mengira FastAPI berjalan di port 8000 dan memberi peringatan port mismatch.
3. Di **Environment Variables**, isi `AI_SERVICE_API_KEY` dan `GEMINI_API_KEY`. Isi nilainya tanpa tanda petik.
4. Tunggu build selesai (sekitar 2-4 menit), lalu buka `https://<nama-container>.containers.snapdeploy.app/health`.
5. Kirim URL dan `AI_SERVICE_API_KEY` ke tim FS lewat jalur privat.

Setiap push ke `main` otomatis di-deploy ulang. Batas free tier 5 deploy per 12 jam, dan build yang gagal ikut dihitung.

## Membuat `AI_SERVICE_API_KEY`

Key ini tidak didapat dari layanan mana pun. Buat sendiri berupa string acak, lalu pasang nilai yang sama di SnapDeploy (`AI_SERVICE_API_KEY`) dan di backend Express (`AI_SERVICE_KEY`):

```powershell
$b = New-Object byte[] 32; [System.Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($b); ($b | ForEach-Object { $_.ToString('x2') }) -join ''
```

Jika key bocor, buat key baru dan ganti di kedua tempat.

## Environment variable

| Variabel | Default | Keterangan |
|---|---|---|
| `AI_SERVICE_API_KEY` | (wajib) | Tanpa ini semua `/api/v1/*` menjawab 503 |
| `GEMINI_API_KEY` | kosong | Kosong berarti draf selalu memakai template |
| `GEMINI_MODEL` | `gemini-3.5-flash-lite` | Model 2.5 hanya tersedia untuk akun yang pernah memakainya |
| `GEMINI_THINKING_LEVEL` | `low` | Kosongkan untuk model Gemini 2.x |
| `GEMINI_TIMEOUT_DETIK` | `10` | Minimal 10; Gemini menolak batas waktu lebih pendek |
| `KODE_STATUS_VALIDASI` | `422` | Ganti ke 400 jika backend memintanya |
| `PORT` | `7860` | Diisi otomatis oleh platform |

## Catatan

- **Container tidur setelah 15 menit tanpa trafik, dan hanya bangun lewat kunjungan browser (sekitar 60-90 detik).** Request dari Express tidak membangunkannya, dan backend akan menjawab 504 setelah timeout 30 detik. Buka `/health` di browser sebelum demo atau sebelum admin memakai fitur AI.
- `Dockerfile` membaca port dari env `PORT` (default 7860), jadi bisa dipakai juga di Render atau platform Docker lain.
- Image serving tidak berisi TensorFlow. Karena model terpilih adalah Random Forest, ini cukup. Jika nanti Neural Network yang terpilih (`models/model.keras`), aktifkan baris `tensorflow-cpu` di `Dockerfile`.
- `models/` ikut disalin ke image, jadi model harus sudah ada di repo sebelum deploy.
