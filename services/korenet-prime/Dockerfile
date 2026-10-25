# KoreNet Prime — Agent OS control plane.
# Build context is the services/ directory (mirrors benjii-prime) so shared
# doctrine modules can be added later without changing the build invocation:
#   az acr build --registry korenetsacr --image korenet-prime:TAG \
#     --file services/korenet-prime/Dockerfile services
FROM python:3.11-slim-bookworm
RUN apt-get update \
 && apt-get install -y --no-install-recommends curl ca-certificates unixodbc \
 && curl -fsSL https://packages.microsoft.com/config/debian/12/packages-microsoft-prod.deb -o /tmp/packages-microsoft-prod.deb \
 && dpkg -i /tmp/packages-microsoft-prod.deb \
 && apt-get update \
 && ACCEPT_EULA=Y apt-get install -y --no-install-recommends msodbcsql18 \
 && rm -f /tmp/packages-microsoft-prod.deb \
 && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY korenet-prime/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
RUN python -c "import pyodbc; assert 'ODBC Driver 18 for SQL Server' in pyodbc.drivers()"
ARG CACHEBUST=0
COPY korenet-prime/*.py /app/
RUN useradd -m -u 1000 appuser
USER appuser
EXPOSE 8080
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8080", "--workers", "1"]
