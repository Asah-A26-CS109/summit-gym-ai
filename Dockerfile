# Image serving Docker (SnapDeploy, Render, atau platform lain). Port dari env PORT, default 7860.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
# Jika model terpilih Neural Network (models/model.keras), aktifkan baris berikut:
# RUN pip install --no-cache-dir tensorflow-cpu==2.19.0

COPY app ./app
COPY pipeline ./pipeline
COPY models ./models

# Jalankan sebagai user non-root
RUN useradd -m appuser
USER appuser

EXPOSE 7860
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-7860}"]
