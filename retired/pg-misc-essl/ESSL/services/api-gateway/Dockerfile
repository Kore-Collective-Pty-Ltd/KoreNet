<<<<<<< origin/main
FROM python:3.11-slim AS base

WORKDIR /app

RUN apt-get update && \
    apt-get install -y --no-install-recommends gcc libpq-dev curl && \
    rm -rf /var/lib/apt/lists/*

COPY services/api-gateway/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY shared/python/essl_common /app/essl_common
COPY services/api-gateway/app /app/app
COPY services/api-gateway/alembic /app/alembic
COPY services/api-gateway/alembic.ini /app/alembic.ini
COPY scripts /app/scripts

ENV PYTHONPATH=/app
ENV PYTHONUNBUFFERED=1

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --retries=3 \
    CMD curl -f http://localhost:8000/health || exit 1

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--log-level", "info"]
=======
FROM python:3.11-slim AS base

WORKDIR /app

# ODBC Driver 18 for SQL Server + unixODBC for aioodbc/pyodbc (Azure SQL; PostgreSQL is retired)
RUN apt-get update && \
    apt-get install -y --no-install-recommends gcc curl gnupg unixodbc-dev && \
    curl -fsSL https://packages.microsoft.com/keys/microsoft.asc | gpg --dearmor -o /usr/share/keyrings/microsoft-prod.gpg && \
    curl -fsSL https://packages.microsoft.com/config/debian/12/prod.list -o /etc/apt/sources.list.d/mssql-release.list && \
    apt-get update && ACCEPT_EULA=Y apt-get install -y --no-install-recommends msodbcsql18 && \
    rm -rf /var/lib/apt/lists/*

COPY services/api-gateway/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY shared/python/essl_common /app/essl_common
COPY services/api-gateway/app /app/app
COPY services/api-gateway/alembic /app/alembic
COPY services/api-gateway/alembic.ini /app/alembic.ini
COPY scripts /app/scripts

ENV PYTHONPATH=/app
ENV PYTHONUNBUFFERED=1

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --retries=3 \
    CMD curl -f http://localhost:8000/health || exit 1

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--log-level", "info"]
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
