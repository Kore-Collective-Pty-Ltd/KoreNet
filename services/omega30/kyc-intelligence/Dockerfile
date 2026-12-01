# syntax=docker/dockerfile:1
FROM python:3.12-slim-bookworm AS base
ADD https://packages.microsoft.com/config/debian/12/packages-microsoft-prod.deb /tmp/packages-microsoft-prod.deb
RUN dpkg -i /tmp/packages-microsoft-prod.deb \
    && apt-get update \
    && ACCEPT_EULA=Y apt-get install -y --no-install-recommends msodbcsql18 unixodbc libcurl4 \
    && rm -rf /var/lib/apt/lists/* /tmp/packages-microsoft-prod.deb

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

RUN groupadd --system kyc && useradd --system --gid kyc --no-create-home kyc

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY kyc ./kyc

USER kyc

EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD python -c "import urllib.request,sys; \
    sys.exit(0) if urllib.request.urlopen('http://127.0.0.1:8080/health').status==200 else sys.exit(1)"

CMD ["uvicorn", "kyc.app:app", "--host", "0.0.0.0", "--port", "8080"]
