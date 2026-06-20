FROM python:3.11-slim AS builder

WORKDIR /build
COPY services/crm-portal/requirements.txt .
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r requirements.txt

FROM python:3.11-slim

LABEL org.opencontainers.image.title="KoreNet CRM Portal" \
      org.opencontainers.image.vendor="KoreNet" \
      org.opencontainers.image.licenses="Proprietary"

RUN groupadd -r korenet && useradd -r -g korenet -u 1001 crm

RUN apt-get update && apt-get install -y --no-install-recommends curl \
    && rm -rf /var/lib/apt/lists/*

COPY --from=builder /usr/local/lib/python3.11/site-packages /usr/local/lib/python3.11/site-packages
COPY --from=builder /usr/local/bin/gunicorn /usr/local/bin/gunicorn

WORKDIR /app
COPY services/crm-portal/ .
COPY services/shared/ /shared/
# Payroll letters / payslips import korenet_infrastructure.sovereign.payroll_letter_fx
# at runtime; without it those saves raise ModuleNotFoundError. Ship only the
# leaf module (no sovereign/__init__.py) so it loads as a PEP 420 namespace
# package and never executes the heavy real sovereign/__init__.py.
COPY korenet_infrastructure/__init__.py /app/korenet_infrastructure/__init__.py
COPY korenet_infrastructure/sovereign/payroll_letter_fx.py /app/korenet_infrastructure/sovereign/payroll_letter_fx.py
RUN mkdir -p /tmp/gunicorn && chown -R crm:korenet /tmp/gunicorn /app /shared /app/korenet_infrastructure

USER 1001

EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
    CMD curl -fsS http://localhost:8080/health || exit 1

CMD ["python", "-m", "gunicorn", \
     "--bind", "0.0.0.0:8080", \
     "--timeout", "600", \
     "--workers", "4", \
     "--worker-connections", "200", \
     "--keep-alive", "5", \
     "app:app"]