FROM python:3.11-slim
WORKDIR /app
# ODBC Driver 18 for SQL Server + pyodbc (PostgreSQL is retired)
RUN apt-get update && apt-get install -y --no-install-recommends curl gnupg \
    && curl -fsSL https://packages.microsoft.com/keys/microsoft.asc | gpg --dearmor -o /usr/share/keyrings/microsoft-prod.gpg \
    && curl -fsSL https://packages.microsoft.com/config/debian/12/prod.list -o /etc/apt/sources.list.d/mssql-release.list \
    && apt-get update && ACCEPT_EULA=Y apt-get install -y --no-install-recommends msodbcsql18 unixodbc \
    && rm -rf /var/lib/apt/lists/*
COPY nostro-services/common/korenet_observability.py /app/
COPY nostro-services/common/_sql_env.py /app/
COPY nostro-services/nostro-reconcile/ /app/
RUN pip install --no-cache-dir pyodbc requests azure-servicebus
CMD ["python", "app.py"]
