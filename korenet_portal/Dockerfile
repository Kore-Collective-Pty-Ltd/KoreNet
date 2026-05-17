FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

COPY pyproject.toml /app/pyproject.toml
RUN pip install \
      "fastapi[standard]==0.115.2" \
      "uvicorn[standard]==0.32.0" \
      "jinja2==3.1.4" \
      "python-multipart==0.0.12" \
      "itsdangerous==2.2.0" \
      "pyyaml==6.0.2"

COPY app /app/app
COPY packs_meta /app/packs_meta

EXPOSE 8080

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8080", "--proxy-headers", "--forwarded-allow-ips=*"]
