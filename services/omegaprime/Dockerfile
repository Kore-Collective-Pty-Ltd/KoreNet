# OmegaPrime — Prime Continuity Kernel + Mission Registry.
# Build context is the services/ directory (mirrors korenet-prime):
#   az acr build --registry korenetsacr --image omegaprime:TAG \
#     --file services/omegaprime/Dockerfile services
FROM python:3.11-slim-bookworm

# ODBC Driver 18 for SQL Server (pyodbc runtime dep).
RUN apt-get update \
 && apt-get install -y --no-install-recommends curl gnupg apt-transport-https \
 && curl -fsSL https://packages.microsoft.com/keys/microsoft.asc \
    | gpg --dearmor -o /usr/share/keyrings/microsoft-prod.gpg \
 && curl -fsSL https://packages.microsoft.com/config/debian/12/prod.list \
    -o /etc/apt/sources.list.d/mssql-release.list \
 && apt-get update \
 && ACCEPT_EULA=Y apt-get install -y --no-install-recommends msodbcsql18 \
 && apt-get clean && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY omegaprime/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
ARG CACHEBUST=0
COPY omegaprime/models.py omegaprime/events.py omegaprime/db.py \
     omegaprime/store.py omegaprime/registry.py omegaprime/kernel.py \
     omegaprime/policy.py omegaprime/app.py omegaprime/worker.py \
     omegaprime/intel_fleet.py \
     shared/agent_self_heartbeat.py \
     shared/koreone_release_assurance.py omegaprime/release_assessment.py /app/
RUN useradd -m -u 1000 appuser
USER appuser
EXPOSE 8080
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8080", "--workers", "1"]
