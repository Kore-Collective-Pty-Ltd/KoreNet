#!/usr/bin/env bash
# verify-production-readiness.sh - Pre-deploy readiness check for all services.
#
# Validates:
#   1. MCP servers (17): k8s manifests, ingresses, health endpoints
#   2. Elite/Apex/Mesh (5): Helm charts, values, ingress config
#   3. Teams apps (2): Helm charts, manifest packages, ingress config
#   4. Umbrella chart wiring: all dependencies present
#   5. Pipeline configs: all go-live pipelines exist
#
# Usage:
#   ./Scripts/deploy/verify-production-readiness.sh [--repo-root /path/to/KoreNet]
set -euo pipefail

REPO_ROOT=""

while [[ $# -gt 0 ]]; do
  case $1 in
    --repo-root) REPO_ROOT="$2"; shift 2 ;;
    *) echo "Unknown arg: $1"; exit 1 ;;
  esac
done

if [ -z "${REPO_ROOT}" ]; then
  SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
  REPO_ROOT="$(cd "${SCRIPT_DIR}/../.." && pwd)"
fi

PASS=0
FAIL=0
WARN=0

pass() { echo "  PASS: $1"; PASS=$((PASS + 1)); }
fail() { echo "  FAIL: $1"; FAIL=$((FAIL + 1)); }
warn() { echo "  WARN: $1"; WARN=$((WARN + 1)); }

echo "========================================"
echo "KoreNet Production Readiness Verification"
echo "  Repo: ${REPO_ROOT}"
echo "  Date: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
echo "========================================"

# ---------------------------------------------------------------
# 1. MCP Servers
# ---------------------------------------------------------------
echo ""
echo ">> 1. MCP Server Fleet (17 servers)"

MCP_SERVERS=(
  korenet graph eventbus runbook-executor
  atomic-settlement control-plane payments settlement
  ull koreoracle sql redis fabric-proxy
  github devin escrow-smart-contracts foundry-toolkit
)

for SERVER in "${MCP_SERVERS[@]}"; do
  DIR="${REPO_ROOT}/deploy/k8s/mcp-${SERVER}"
  if [ -d "${DIR}" ]; then
    if [ -f "${DIR}/deployment.yaml" ]; then
      pass "mcp-${SERVER}/deployment.yaml exists"
    else
      fail "mcp-${SERVER}/deployment.yaml MISSING"
    fi
    if [ -f "${DIR}/service.yaml" ]; then
      pass "mcp-${SERVER}/service.yaml exists"
    else
      fail "mcp-${SERVER}/service.yaml MISSING"
    fi
  else
    fail "mcp-${SERVER} directory MISSING"
  fi
done

# Check ingresses
if [ -f "${REPO_ROOT}/deploy/k8s/mcp-ingresses.yaml" ]; then
  pass "mcp-ingresses.yaml exists"
  for SERVER in "${MCP_SERVERS[@]}"; do
    if grep -q "mcp-${SERVER}" "${REPO_ROOT}/deploy/k8s/mcp-ingresses.yaml"; then
      pass "mcp-${SERVER} ingress entry present"
    else
      warn "mcp-${SERVER} not found in mcp-ingresses.yaml"
    fi
  done
else
  fail "mcp-ingresses.yaml MISSING"
fi

# mcp-sql replaces the retired mcp-postgres (epic #7978). Verify the
# replacement manifests carry the expected contract and that the retired
# manifests have not been reintroduced.
echo ""
echo ">> 1a. mcp-sql (replaces retired mcp-postgres)"

for RETIRED in mcp-postgres mcp-postgres-crm; do
  if [ -e "${REPO_ROOT}/deploy/k8s/${RETIRED}" ]; then
    fail "deploy/k8s/${RETIRED} reintroduced (retired; replaced by mcp-sql / mcp-sql-crm)"
  else
    pass "deploy/k8s/${RETIRED} absent (retired)"
  fi
done

MCP_SQL_DIR="${REPO_ROOT}/deploy/k8s/mcp-sql"
if [ -f "${MCP_SQL_DIR}/deployment.yaml" ] && [ -f "${MCP_SQL_DIR}/service.yaml" ]; then
  if python3 - "${MCP_SQL_DIR}/deployment.yaml" "${MCP_SQL_DIR}/service.yaml" <<'PY'
import sys
import yaml

NAME = "mcp-sql"
NAMESPACE = "korenet-copilot"
PORT_NAME = "health"
PORT = 8080

def load(path, kind):
    with open(path, "r", encoding="utf-8") as fh:
        docs = [d for d in yaml.safe_load_all(fh) if isinstance(d, dict) and d.get("kind") == kind]
    return [d for d in docs if (d.get("metadata") or {}).get("name") == NAME]

bad = []
deps = load(sys.argv[1], "Deployment")
svcs = load(sys.argv[2], "Service")
if len(deps) != 1:
    bad.append(f"expected exactly one Deployment/{NAME}, found {len(deps)}")
if len(svcs) != 1:
    bad.append(f"expected exactly one Service/{NAME}, found {len(svcs)}")

for dep in deps:
    if (dep.get("metadata") or {}).get("namespace") != NAMESPACE:
        bad.append(f"Deployment/{NAME} namespace is not {NAMESPACE}")
    pod = ((dep.get("spec") or {}).get("template") or {}).get("spec") or {}
    containers = [c for c in pod.get("containers") or [] if c.get("name") == NAME]
    if not containers:
        bad.append(f"Deployment/{NAME} has no container named {NAME}")
    for c in containers:
        ports = {p.get("name"): p.get("containerPort") for p in c.get("ports") or []}
        if ports.get(PORT_NAME) != PORT:
            bad.append(f"container {NAME} port {PORT_NAME!r} is {ports.get(PORT_NAME)!r}, expected {PORT}")
        if "@sha256:" not in str(c.get("image", "")):
            bad.append(f"container {NAME} image is not digest-pinned")
        for probe in ("livenessProbe", "readinessProbe"):
            if not c.get(probe):
                bad.append(f"container {NAME} missing {probe}")

for svc in svcs:
    if (svc.get("metadata") or {}).get("namespace") != NAMESPACE:
        bad.append(f"Service/{NAME} namespace is not {NAMESPACE}")
    ports = {p.get("name"): p.get("port") for p in (svc.get("spec") or {}).get("ports") or []}
    if ports.get(PORT_NAME) != PORT:
        bad.append(f"Service/{NAME} port {PORT_NAME!r} is {ports.get(PORT_NAME)!r}, expected {PORT}")

if bad:
    print("\n".join(bad))
    raise SystemExit(1)
PY
  then
    pass "mcp-sql manifests: korenet-copilot/mcp-sql, port health/8080, digest-pinned, probed"
  else
    fail "mcp-sql manifests do not match the expected contract"
  fi
else
  fail "deploy/k8s/mcp-sql manifests MISSING"
fi

# The mcp-sql host ingress (mcp-sql.korenet.cloud) is delivered by a separate
# governed runbook that repoints the former mcp-postgres ingress; its absence
# from the repo is a WARN, not a FAIL.
if grep -rqs "mcp-sql\.korenet\.cloud" "${REPO_ROOT}/deploy/k8s"; then
  pass "mcp-sql.korenet.cloud ingress host declared under deploy/k8s"
else
  warn "mcp-sql.korenet.cloud ingress host not declared under deploy/k8s (pending governed ingress repoint)"
fi

# Security gate: every mcp-* ingress must enforce mTLS.
echo ""
echo ">> 1b. MCP Ingress mTLS Enforcement"

MCP_INGRESS_MANIFESTS=(
  "deploy/k8s/mcp-ingresses.yaml"
  "deploy/k8s/mcp-readonly-fleet.yaml"
  "deploy/k8s/mcp-intelligence-ingresses.yaml"
  "deploy/k8s/mcp-brain-layer.yaml"
  "deploy/k8s/mcp-workiq.yaml"
  "deploy/k8s/mcp-koreaudit.yaml"
  "deploy/k8s/mcp-life-os.yaml"
  "deploy/k8s/mcp-skills-testing.yaml"
  "deploy/k8s/mcp-golive-ingress.yaml"
  "deploy/k8s/mcp-eventbus/ingress.yaml"
)
# deploy/k8s/mcp-postgres-crm/ingress.yaml was removed with the retired
# mcp-postgres(-crm) servers (epic #7978); mcp-sql-crm ships no ingress.

for REL in "${MCP_INGRESS_MANIFESTS[@]}"; do
  FILE="${REPO_ROOT}/${REL}"
  if [ ! -f "${FILE}" ]; then
    fail "${REL} MISSING"
    continue
  fi

  if python3 - "${FILE}" <<'PY'
import sys
import yaml

path = sys.argv[1]
with open(path, "r", encoding="utf-8") as fh:
    docs = list(yaml.safe_load_all(fh))

bad = []
for doc in docs:
    if not isinstance(doc, dict) or doc.get("kind") != "Ingress":
        continue
    md = doc.get("metadata") or {}
    name = md.get("name", "")
    ns = md.get("namespace", "default")
    rules = (doc.get("spec") or {}).get("rules") or []
    hosts = [r.get("host", "") for r in rules if isinstance(r, dict)]
    is_mcp = name.startswith("mcp-") or any("mcp-" in h for h in hosts)
    if not is_mcp:
        continue
    ann = md.get("annotations") or {}
    if ann.get("nginx.ingress.kubernetes.io/auth-tls-verify-client") != "on":
        bad.append(f"{ns}/{name}: missing auth-tls-verify-client=on")
        continue
    secret = ann.get("nginx.ingress.kubernetes.io/auth-tls-secret")
    expected = "default/korenet-client-mtls" if ns == "default" else f"{ns}/korenet-client-mtls"
    if secret != expected:
        bad.append(f"{ns}/{name}: auth-tls-secret={secret!r}, expected {expected!r}")

if bad:
    print("\n".join(bad))
    raise SystemExit(1)
PY
  then
    pass "${REL} enforces mTLS on all mcp-* ingresses"
  else
    fail "${REL} has mcp ingresses without required mTLS policy"
  fi
done

# ---------------------------------------------------------------
# 2. Elite/Apex/Mesh Apps
# ---------------------------------------------------------------
echo ""
echo ">> 2. Elite/Apex/Mesh Apps (5 services)"

ELITE_MESH_SERVICES=(elite-bank apikoremesh globalmesh globalmesh-dashboard koremesh)
CHART_BASE="${REPO_ROOT}/Infrastructure/helm/korenet-umbrella/charts"

for SVC in "${ELITE_MESH_SERVICES[@]}"; do
  if [ -d "${CHART_BASE}/${SVC}" ]; then
    pass "${SVC} Helm chart directory exists"
    if [ -f "${CHART_BASE}/${SVC}/Chart.yaml" ]; then
      pass "${SVC}/Chart.yaml exists"
    else
      fail "${SVC}/Chart.yaml MISSING"
    fi
    if [ -f "${CHART_BASE}/${SVC}/values.yaml" ]; then
      pass "${SVC}/values.yaml exists"
    else
      warn "${SVC}/values.yaml missing (may use umbrella defaults)"
    fi
    if [ -d "${CHART_BASE}/${SVC}/templates" ]; then
      if [ -f "${CHART_BASE}/${SVC}/templates/deployment.yaml" ]; then
        pass "${SVC}/templates/deployment.yaml exists"
      else
        fail "${SVC}/templates/deployment.yaml MISSING"
      fi
    else
      fail "${SVC}/templates directory MISSING"
    fi
  else
    fail "${SVC} Helm chart MISSING"
  fi
done

# ---------------------------------------------------------------
# 3. Teams Apps
# ---------------------------------------------------------------
echo ""
echo ">> 3. Teams Apps (2 services)"

TEAMS_SERVICES=(korenet-msteams teams-approval-integration)

for SVC in "${TEAMS_SERVICES[@]}"; do
  if [ -d "${CHART_BASE}/${SVC}" ]; then
    pass "${SVC} Helm chart directory exists"
    if [ -f "${CHART_BASE}/${SVC}/Chart.yaml" ]; then
      pass "${SVC}/Chart.yaml exists"
    else
      fail "${SVC}/Chart.yaml MISSING"
    fi
    if [ -d "${CHART_BASE}/${SVC}/templates" ]; then
      pass "${SVC}/templates directory exists"
    else
      fail "${SVC}/templates directory MISSING"
    fi
  else
    fail "${SVC} Helm chart MISSING"
  fi
done

# Teams manifest packages
MANIFEST_DIR="${REPO_ROOT}/_publish_msteams_tmp/TeamsAppPackages"
if [ -d "${MANIFEST_DIR}" ]; then
  ZIP_COUNT=$(find "${MANIFEST_DIR}" -name "*.zip" | wc -l)
  pass "TeamsAppPackages: ${ZIP_COUNT} zip package(s)"
else
  warn "TeamsAppPackages directory not found"
fi

AGENT_DIR="${REPO_ROOT}/_publish_msteams_tmp/TeamsAgentManifests"
if [ -d "${AGENT_DIR}" ]; then
  AGENT_COUNT=$(find "${AGENT_DIR}" -maxdepth 1 -mindepth 1 -type d | wc -l)
  pass "TeamsAgentManifests: ${AGENT_COUNT} agent manifest(s)"
else
  warn "TeamsAgentManifests directory not found"
fi

# ---------------------------------------------------------------
# 4. Umbrella Chart Wiring
# ---------------------------------------------------------------
echo ""
echo ">> 4. Umbrella Chart Dependencies"

UMBRELLA_CHART="${REPO_ROOT}/Infrastructure/helm/korenet-umbrella/Chart.yaml"
if [ -f "${UMBRELLA_CHART}" ]; then
  pass "Umbrella Chart.yaml exists"
  ALL_REQUIRED=(
    "${ELITE_MESH_SERVICES[@]}"
    "${TEAMS_SERVICES[@]}"
  )
  for SVC in "${ALL_REQUIRED[@]}"; do
    if grep -q "name: ${SVC}" "${UMBRELLA_CHART}"; then
      pass "${SVC} in umbrella dependencies"
    else
      fail "${SVC} MISSING from umbrella dependencies"
    fi
  done
else
  fail "Umbrella Chart.yaml MISSING"
fi

# ---------------------------------------------------------------
# 5. Pipeline Configs
# ---------------------------------------------------------------
echo ""
echo ">> 5. Azure DevOps Pipelines"

PIPELINES=(
  "pipelines/go-live-korenet-api.yml"
  "pipelines/go-live-mcp-fleet.yml"
  "pipelines/go-live-elite-apex-mesh.yml"
  "pipelines/go-live-teams-apps.yml"
  "pipelines/templates/aks-deploy.yml"
  "pipelines/templates/helm-validate.yml"
  ".azure/pipelines/go-live-full-stack-deploy.yml"
  ".azure/pipelines/korenet-infrastructure-fastapi-deploy.yml"
)

for PIPELINE in "${PIPELINES[@]}"; do
  if [ -f "${REPO_ROOT}/${PIPELINE}" ]; then
    pass "${PIPELINE} exists"
  else
    fail "${PIPELINE} MISSING"
  fi
done

# ---------------------------------------------------------------
# 6. Deploy Scripts
# ---------------------------------------------------------------
echo ""
echo ">> 6. Deploy Scripts"

SCRIPTS=(
  "Scripts/deploy/deploy-mcp-fleet.sh"
  "Scripts/deploy/deploy-elite-apex-mesh.sh"
  "Scripts/deploy/deploy-teams-apps.sh"
  "Scripts/deploy/rollout-korenet-api.sh"
  "Scripts/deploy/deploy-fastapi-aks.sh"
  "Scripts/deploy/verify-production-readiness.sh"
)

for SCRIPT in "${SCRIPTS[@]}"; do
  if [ -f "${REPO_ROOT}/${SCRIPT}" ]; then
    if [ -x "${REPO_ROOT}/${SCRIPT}" ]; then
      pass "${SCRIPT} exists and executable"
    else
      warn "${SCRIPT} exists but not executable"
    fi
  else
    fail "${SCRIPT} MISSING"
  fi
done

# ---------------------------------------------------------------
# Summary
# ---------------------------------------------------------------
echo ""
echo "========================================"
echo "READINESS SUMMARY"
echo "  PASS: ${PASS}"
echo "  WARN: ${WARN}"
echo "  FAIL: ${FAIL}"
echo "========================================"

if [ "${FAIL}" -gt 0 ]; then
  echo "RESULT: NOT READY (${FAIL} failure(s))"
  exit 1
else
  echo "RESULT: READY FOR PRODUCTION DEPLOY"
  exit 0
fi
