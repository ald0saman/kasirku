FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    TZ=Asia/Jakarta

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt \
    && pip install --no-cache-dir "gunicorn>=22.0.0"

COPY app.py database.py models.py repositories.py services.py pdf_service.py ./
COPY static/ ./static/
COPY templates/ ./templates/
COPY sql/ ./sql/

RUN mkdir -p /app/backups \
    && adduser --disabled-password --gecos "" kasirku \
    && chown -R kasirku:kasirku /app

USER kasirku

EXPOSE 5000

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:5000/login', timeout=3)" || exit 1

CMD ["gunicorn", "--bind", "0.0.0.0:5000", "--workers", "2", "--threads", "4", "--timeout", "120", "app:app"]
