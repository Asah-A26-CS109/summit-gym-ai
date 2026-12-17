# Uji akhir layanan AI

Mengikuti Rencana Pengujian di project plan (endpoint prediksi, input salah, kegagalan Gemini).
Model: `random_forest-20261212` (model asli).
Kasus API key salah memanggil Gemini asli; timeout, kuota habis, dan draf mengarang disimulasikan
karena tidak bisa dipicu dengan sengaja. Uji 10 draf dengan Gemini asli ada di `reports/coba_reminder.md`.

| Fitur | Kasus | HTTP | Sesuai harapan | Respons (ringkas) |
|---|---|---|---|---|
| Prediksi (input valid) | 2 member: aktif dan tanpa kunjungan | 200 | ya | `{"message": "Prediksi berhasil", "data": {"hasil": [{"id_member": 12, "skor": 0.6579, "label": "Sedang"}, {"id_member": 13, "skor": 0.923, "label": "Tinggi"}]}}` |
| Prediksi (input salah) | field wajib `nama_paket` tidak dikirim | 422 | ya | `{"message": "Input tidak valid: members.0.nama_paket - Field required", "data": [{"field": "members.0.nama_paket", "pesan": "Field required"}]}` |
| Prediksi (input salah) | `jumlah_perpanjangan` negatif | 422 | ya | `{"message": "Input tidak valid: members.0.jumlah_perpanjangan - Input should be greater than or equal to 0", "data": [{"field": "members.0.jumlah_perpanjangan", "pesan": "Input should be greater than or equal to 0"}]}` |
| Prediksi (input salah) | `jumlah_perpanjangan` bertipe teks | 422 | ya | `{"message": "Input tidak valid: members.0.jumlah_perpanjangan - Input should be a valid integer, unable to parse string as an integer", "data": [{"field": "members.0.jumlah_perpanjangan", "pesan": "Input should be a valid integer, unable to parse string as an integer"}]}` |
| Prediksi (input salah) | `nama_paket` di luar pilihan | 422 | ya | `{"message": "Input tidak valid: members.0.nama_paket - Input should be 'Gym' or 'Gym+Treadmill'", "data": [{"field": "members.0.nama_paket", "pesan": "Input should be 'Gym' or 'Gym+Treadmill'"}]}` |
| Prediksi (input salah) | format tanggal salah | 422 | ya | `{"message": "Input tidak valid: members.0.tanggal_akhir - format tanggal harus yyyy-mm-dd", "data": [{"field": "members.0.tanggal_akhir", "pesan": "format tanggal harus yyyy-mm-dd"}]}` |
| Prediksi (tanpa API key) | header `X-API-Key` tidak dikirim | 401 | ya | `{"message": "API key tidak valid atau tidak dikirim", "data": null}` |
| Server tetap hidup | `/health` setelah semua input salah | 200 | ya | `{"message": "Layanan AI berjalan", "data": {"status": "ok", "model_version": "random_forest-20261212", "model_termuat": true, "gemini_terkonfigurasi": true}}` |
| Kegagalan Gemini | API key Gemini salah (panggilan asli ke Gemini) | 200 | ya | `{"message": "Layanan AI sedang tidak tersedia, memakai template standar", "data": {"sumber": "template", "draf": "Halo Kak Budi Santoso, kami dari Summit Gym ingin mengingatkan bahwa membership paket Gym ..."}}` |
| Kegagalan Gemini | Gemini timeout (disimulasikan) | 200 | ya | `{"message": "Layanan AI sedang tidak tersedia, memakai template standar", "data": {"sumber": "template", "draf": "Halo Kak Budi Santoso, kami dari Summit Gym ingin mengingatkan bahwa membership paket Gym ..."}}` |
| Kegagalan Gemini | Kuota Gemini habis / 429 (disimulasikan) | 200 | ya | `{"message": "Layanan AI sedang tidak tersedia, memakai template standar", "data": {"sumber": "template", "draf": "Halo Kak Budi Santoso, kami dari Summit Gym ingin mengingatkan bahwa membership paket Gym ..."}}` |
| Kegagalan Gemini | Draf mengarang diskon dan harga (disimulasikan) | 200 | ya | `{"message": "Draf AI tidak lolos validasi, memakai template standar", "data": {"sumber": "template", "draf": "Halo Kak Budi Santoso, kami dari Summit Gym ingin mengingatkan bahwa membership paket Gym ..."}}` |
| Draf pesan (input salah) | `nama` berisi karakter terlarang | 422 | ya | `{"message": "Input tidak valid: nama - String should match pattern '^[A-Za-zÀ-ÖØ-öø-ÿ][A-Za-zÀ-ÖØ-öø-ÿ .'\\-]*$'", "data": [{"field": "nama", "pesan": "String should match pattern '^[A-Za-zÀ-ÖØ-öø-ÿ][A-Za-zÀ-ÖØ-öø-ÿ .'\\-]*$'"}]}` |

**Sesuai harapan: 13/13**
