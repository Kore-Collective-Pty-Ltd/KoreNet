# syntax=docker/dockerfile:1
FROM python:3.11-slim-bookworm AS base
RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates curl \
    && curl -fsSL https://packages.microsoft.com/config/debian/12/packages-microsoft-prod.deb -o /tmp/packages-microsoft-prod.deb \
    && dpkg -i /tmp/packages-microsoft-prod.deb \
    && apt-get update \
    && ACCEPT_EULA=Y apt-get install -y --no-install-recommends msodbcsql18 unixodbc \
    && rm -rf /var/lib/apt/lists/* /tmp/packages-microsoft-prod.deb

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

RUN groupadd --system pcr && useradd --system --gid pcr --home /app pcr

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY pcr ./pcr
# fencing.py is a vendored copy of services/shared/fencing.py (leader election
# for the reconcile loop) — keep it byte-identical.
# payment_truth.py + koreid.py are vendored copies of services/shared/ providing
# the durable JsonlDedupeStore backing pcr.idempotency — keep byte-identical.
COPY fencing.py ./fencing.py
COPY payment_truth.py ./payment_truth.py
COPY koreid.py ./koreid.py

USER pcr

EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD python -c "import urllib.request,sys; \
        sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8080/health').status==200 else 1)"

CMD ["uvicorn", "pcr.app:app", "--host", "0.0.0.0", "--port", "8080"]
