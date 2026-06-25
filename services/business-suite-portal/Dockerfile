FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

RUN useradd -m -u 1000 appuser
USER appuser

EXPOSE 8080

# KORENET_API_BASE must point at the unified KoreNet API (Swagger + all module data).
ENV KORENET_API_BASE=http://korenet-api:8000

CMD ["gunicorn", "--bind", "0.0.0.0:8080", "--workers", "2", "--threads", "8", "--timeout", "120", "app:app"]
