# Omega Evolution — continuous program-state recompute (OmegaPrime W016).
#
# Minimal image carrying only the OMEGA orchestration scripts. Build context
# is the REPOSITORY ROOT (the COPY paths mirror the repo layout):
#
#   az acr build --registry korenetsacr \
#     --image omega-evolution:<tag> \
#     --file services/omega-evolution/Dockerfile .
#
# For local/staged builds a context containing only Scripts/ works too —
# the COPY paths below are all that is required.
FROM python:3.11-slim-bookworm

ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1

WORKDIR /repo

COPY Scripts/omega_gap_matrix ./Scripts/omega_gap_matrix
COPY Scripts/omega_orchestrate.py Scripts/omega_convergence.py ./Scripts/

# Runs as root deliberately: the CronJob mounts an RWX Azure Files PVC at
# /repo/config/omega, /repo/config/orchestration/workorders and
# /repo/docs/omega-gap-matrix (fsGroup-owned share). No other writes occur.
USER root

CMD ["python", "Scripts/omega_orchestrate.py"]
