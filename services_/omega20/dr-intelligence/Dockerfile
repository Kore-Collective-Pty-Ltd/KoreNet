FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

RUN groupadd --system dr && useradd --system --gid dr --home /app dr

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY dr ./dr

USER dr

EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD python -c "import urllib.request,sys; sys.exit(0) if urllib.request.urlopen('http://127.0.0.1:8080/health', timeout=4).getcode()==200 else sys.exit(1)"

CMD ["uvicorn", "dr.app:app", "--host", "0.0.0.0", "--port", "8080"]