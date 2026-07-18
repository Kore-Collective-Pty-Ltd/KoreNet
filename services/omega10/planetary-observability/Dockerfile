# syntax=docker/dockerfile:1
FROM python:3.11-slim AS base

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# Non-root runtime user.
RUN groupadd --system pom && useradd --system --gid pom --home /app pom

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY pom ./pom

USER pom

EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD python -c "import urllib.request,sys; \
        sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8080/health').status==200 else 1)"

CMD ["uvicorn", "pom.app:app", "--host", "0.0.0.0", "--port", "8080"]
