---
title: Summit Gym AI
emoji: 🏋️
colorFrom: blue
colorTo: gray
sdk: docker
app_port: 7860
pinned: false
short_description: Layanan AI Summit Gym (risiko perpanjangan dan draf pesan)
---

# Summit Gym AI

Layanan FastAPI untuk capstone Asah 2026 tim A26-CS109. Dipanggil oleh backend Express, bukan langsung dari browser.

- `GET /health`: status layanan, tanpa key.
- `GET /docs`: Swagger UI.
- `POST /api/v1/predict-renewal-risk` dan `POST /api/v1/generate-reminder`: wajib header `X-API-Key`.

Kode sumber dan dokumentasi lengkap: https://github.com/Asah-A26-CS109/summit-gym-ai

Isi Space ini disalin otomatis oleh `scripts/deploy_hf.ps1` dari repo GitHub. Jangan mengedit file di Space langsung.
