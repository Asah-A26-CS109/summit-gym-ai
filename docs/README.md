# Dokumentasi Summit Gym AI

Penjelasan lengkap layanan AI, dipecah per topik. Ringkasannya ada di [README utama](../README.md).

Kalau baru pertama membaca, ikuti urutan nomornya. Kalau hanya butuh satu hal, langsung buka file yang sesuai:

| File | Isi | Untuk siapa |
|---|---|---|
| [01-masalah-dan-definisi.md](01-masalah-dan-definisi.md) | Masalah admin, arsitektur, definisi label "tidak memperpanjang", titik prediksi, dan 8 fitur model | Semua pembaca, terutama penilai |
| [02-kontrak-api.md](02-kontrak-api.md) | Endpoint, contoh request dan response, kode error, aturan validasi | Tim FS (backend Express) |
| [03-model-dan-evaluasi.md](03-model-dan-evaluasi.md) | Perbandingan model, penanganan imbalance, tuning, temuan, file model | Penilai, tim DS |
| [04-draf-pesan-gemini.md](04-draf-pesan-gemini.md) | Prompt, validator, fallback template, hasil uji 10 draf | Penilai, tim FS |
| [05-menjalankan-lokal.md](05-menjalankan-lokal.md) | Setup Python, mengambil data dari repo DS, menjalankan server, tes, training | Developer |
| [06-deploy.md](06-deploy.md) | Deploy ke SnapDeploy, env var, catatan container tidur | Developer, tim FS |
| [07-pengujian.md](07-pengujian.md) | Rencana pengujian project plan dan hasilnya, integrasi dengan backend | Penilai, tim FS |
| [08-data-dan-sumber.md](08-data-dan-sumber.md) | Sumber data, library yang dipakai, keterbatasan data dummy | Penilai |

Semua angka model berasal dari data dummy buatan tim DS, bukan data asli Summit Gym. Lihat [08-data-dan-sumber.md](08-data-dan-sumber.md#keterbatasan-data-dummy).
