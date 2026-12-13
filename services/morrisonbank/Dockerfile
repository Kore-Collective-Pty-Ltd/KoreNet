FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

RUN useradd -m -u 1000 appuser
USER appuser

EXPOSE 8080

# Gunicorn with a single worker class default; the in-memory store is per-process,
# so for multi-replica/multi-worker durability set MORRISONBANK_PG_CONNECTION_STRING.
CMD ["gunicorn", "--bind", "0.0.0.0:8080", "--workers", "1", "--threads", "8", "--timeout", "120", "app:app"]
