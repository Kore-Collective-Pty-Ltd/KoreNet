# Build context is the services/ directory so the shared doctrine modules
# (services/shared) and this service (services/benjii-prime) are both available:
#   az acr build --registry korenetsacr --image benjii-prime:TAG \
#     --file services/benjii-prime/Dockerfile services
FROM python:3.11-slim
WORKDIR /app
COPY benjii-prime/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
# Cache-bust: ACR Tasks caches the COPY layer; bump CACHEBUST (--build-arg) to
# force the doctrine modules to re-copy when their contents change.
ARG CACHEBUST=0
# Canonical doctrine modules (single source of truth).
COPY shared/koreid.py shared/agent_self_heartbeat.py shared/benjii_prime.py shared/vectorzulu.py shared/vectormesh.py shared/vectormesh_ingest.py shared/quest_security.py shared/korechain.py shared/liquidity_engine.py shared/quest_diagnostics.py shared/payment_validator.py shared/fabric_bind.py shared/benjii_outbound.py /app/
# Benjii Prime runtime end-state modules (policy-governed, event-driven loop).
COPY shared/benjii_runtime_domain.py shared/benjii_eventbus.py shared/benjii_audit.py shared/benjii_policy.py shared/benjii_approvals.py shared/benjii_breakglass.py shared/benjii_simulation.py shared/benjii_release.py shared/benjii_agents.py shared/benjii_loop.py shared/benjii_prime_runtime.py shared/benjii_sqga.py /app/
COPY benjii-prime/korenet_prime_client.py benjii-prime/agent_mail_commit.py benjii-prime/benjii_mcp_transport.py benjii-prime/app.py /app/
RUN useradd -m -u 1000 appuser
USER appuser
EXPOSE 8080
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8080", "--workers", "1"]
