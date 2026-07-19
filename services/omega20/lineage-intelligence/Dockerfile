FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

RUN groupadd --system lin && useradd --system --gid lin --home /app lin

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY lin ./lin

USER lin

EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD python -c "import urllib.request,sys; sys.exit(0) if urllib.request.urlopen('http://127.0.0.1:8080/health', timeout=4).status == 200 else sys.exit(1)"

CMD ["uvicorn", "lin.app:app", "--host", "0.0.0.0", "--port", "8080"]
