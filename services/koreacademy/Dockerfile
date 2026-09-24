FROM python:3.11-slim

LABEL org.opencontainers.image.title="KoreAcademy" \
      org.opencontainers.image.vendor="KoreNet" \
      org.opencontainers.image.licenses="Proprietary"

WORKDIR /app

COPY koreacademy/requirements.txt .
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r requirements.txt

COPY koreacademy/ .
COPY shared/ /shared/

RUN useradd -m -u 1000 appuser
USER appuser

ENV HOME=/home/appuser \
    KORENET_API_BASE=http://korenet-api:8000

EXPOSE 8080

CMD ["gunicorn", "--bind", "0.0.0.0:8080", "--workers", "2", "--threads", "8", "--timeout", "120", "app:app"]
