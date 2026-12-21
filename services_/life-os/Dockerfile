# KoreNet LIFE OS — life.korenet.cloud (Genesis Block 07 sovereign OS surface).
# Build (context = services/, so the shared domain modules are included):
#   az acr build --registry korenetsacr --image life-os:TAG \
#     --file services/life-os/Dockerfile services
FROM python:3.11-slim
WORKDIR /app
COPY life-os/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

ARG CACHEBUST=0
# The LIFE OS app composes the already-tested Genesis Block 07 domain modules.
# Copy the shared modules alongside the app so top-level imports resolve on /app.
COPY shared/koreid.py \
     shared/governance_constitution.py \
     shared/trust_registry.py \
     shared/verifiable_credentials.py \
     shared/reputation_engine.py \
     shared/contribution_revenue.py \
     shared/monetary_ledger.py \
     shared/wallet_treasury.py \
     shared/event_lineage.py \
     shared/decision_log.py \
     shared/exchange_network.py \
     shared/policy_engine.py \
     shared/event_governance.py \
     shared/economic_intelligence.py \
     shared/audit_evidence.py \
     shared/compliance_screening.py \
     shared/public_goods.py \
     shared/social_recovery.py \
     shared/saga_orchestrator.py \
     shared/proof_of_reserves.py \
     shared/rate_limiter.py \
     shared/trusted_timestamp.py \
     shared/programmable_money.py \
     shared/collateral_credit.py \
     shared/staking.py \
     shared/netting.py \
     /app/
COPY life-os/app.py life-os/life_fleet.py /app/

RUN useradd -m -u 1000 appuser
USER appuser
EXPOSE 8080
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8080", "--workers", "2"]
