# =============================================================================
# Overlay image for the gated KoreID fleet issuance Job.
#
# WHY AN OVERLAY IS NEEDED
#   The deployed korenet-infrastructure-fastapi image already bakes in symbolic/
#   (Dockerfile L38 -> covers the koreid_service.py by-path load of
#   symbolic/core/koreid_display_service.py) and korenet_infrastructure/, BUT it
#   does NOT COPY Scripts/ or infra/agent-registry/agents.yaml, and the script
#   hard-fails without _all_employees_extracted.json (_load_workforce_roster
#   raises FileNotFoundError). This overlay layers exactly those three files onto
#   the deployed base so `python Scripts/issue_fleet_koreids.py` can run in-image.
#   This replicates the proven workforce overlay (20260712-koreid-issue-v2).
#
# BUILD (operator, from repo root)
#   az acr build --registry korenetsacr \
#     --image korenet/korenet-infrastructure-fastapi:koreid-issue-$(Get-Date -f yyyyMMdd) \
#     --file infra/agent-identity/jobs/koreid-issue-overlay.Dockerfile .
#   Then set that tag as the Job image in koreid-fleet-bio-esim-issue.job.yaml.
#
# The overlay adds NO new dependencies (the base already has redis/web3/pyyaml/
# azure-identity etc. for the fastapi app); it only layers source files.
# =============================================================================
ARG BASE=korenetsacr.azurecr.io/korenet/korenet-infrastructure-fastapi:6f0836dcf429
FROM ${BASE}

# The fleet-issuance script (not baked into the base image).
COPY Scripts/issue_fleet_koreids.py /app/Scripts/issue_fleet_koreids.py

# Canonical fleet registry the script reads (REPO_ROOT/infra/agent-registry).
COPY infra/agent-registry/agents.yaml /app/infra/agent-registry/agents.yaml

# Canonical workforce roster — _load_workforce_roster() FileNotFoundErrors
# without it even when only the agent bio/esim children are being minted.
COPY _all_employees_extracted.json /app/_all_employees_extracted.json

# symbolic/ (incl. symbolic/core/koreid_display_service.py) is ALREADY in the
# base image, so it is intentionally not re-copied here.

# The Job overrides the entrypoint with `python Scripts/issue_fleet_koreids.py`;
# no CMD change is required.
