# syntax=docker/dockerfile:1
FROM python:3.11-slim AS base

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

RUN groupadd --system setrisk && useradd --system --gid setrisk --home /app setrisk

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY setrisk ./setrisk

USER setrisk

EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD python -c "import urllib.request,sys; \
        sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8080/health').status==200 else 1)"

CMD ["uvicorn", "setrisk.app:app", "--host", "0.0.0.0", "--port", "8080"]
