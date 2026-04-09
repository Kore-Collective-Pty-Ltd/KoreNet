# syntax=docker/dockerfile:1
FROM python:3.13-slim
LABEL version="77.7.7"

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# Install system deps for reportlab/openpyxl if needed
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libfreetype6-dev \
    libjpeg-dev \
    libffi-dev \
    && rm -rf /var/lib/apt/lists/*

# Copy only dependency manifests first for better caching
COPY requirements.txt ./
RUN pip install --upgrade pip && pip install -r requirements.txt

# Copy source
COPY . .

# Allow mounting an external output directory
VOLUME ["/data"]

# Default entrypoint generates all reports to /data (override with args)
ENTRYPOINT ["python", "scripts/generate_kip_reports.py"]
CMD ["--output-dir", "/data", "--formats", "pdf,xlsx,csv,json", "--overwrite"]
