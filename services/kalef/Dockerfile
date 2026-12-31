# K-ALEF — Agent Learning and Evolution Fabric.
# Build context is the services/ directory (mirrors omegaprime):
#   az acr build --registry korenetsacr --image kalef:TAG \
#     --file services/kalef/Dockerfile services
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
COPY kalef/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
ARG CACHEBUST=0
COPY kalef/adapters.py kalef/approvals.py kalef/db.py kalef/events.py \
     kalef/evolution.py kalef/feedback.py kalef/knowledge.py kalef/learning.py \
     kalef/mcp_tools.py kalef/models.py kalef/predictive.py kalef/registry.py \
     kalef/release.py kalef/routing.py kalef/store.py kalef/app.py kalef/worker.py \
     kalef/essl_evaluation.py kalef/essl_artifacts.py kalef/essl_local_bridge.py \
     kalef/essl_worker.py kalef/essl_bindings.py \
     shared/agent_self_heartbeat.py /app/
RUN useradd -m -u 1000 appuser
USER appuser
EXPOSE 8080
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8080", "--workers", "1"]
