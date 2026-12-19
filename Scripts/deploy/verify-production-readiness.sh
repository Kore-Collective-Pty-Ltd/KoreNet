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

# Explicit internal SQL MCP manifest contract (not an ingress check).
MCP_SQL_DIR="${REPO_ROOT}/deploy/k8s/mcp-sql"
if python3 - "${MCP_SQL_DIR}/deployment.yaml" "${MCP_SQL_DIR}/service.yaml" <<'PY'
import re
import sys
from pathlib import Path

import yaml

try:
    deployment, service = (
        yaml.safe_load(Path(path).read_text(encoding="utf-8")) for path in sys.argv[1:]
    )
except (OSError, ValueError, yaml.YAMLError) as exc:
    print(f"SQL MCP manifests could not be loaded: {type(exc).__name__}")
    raise SystemExit(1)

errors = []

def require(condition, reason):
    if not condition:
        errors.append(reason)

for resource, kind in ((deployment, "Deployment"), (service, "Service")):
    metadata = resource.get("metadata") or {}
    require(resource.get("kind") == kind, f"expected {kind}")
    require(metadata.get("name") == "mcp-sql", f"{kind} must be mcp-sql")
    require(metadata.get("namespace") == "korenet-copilot", f"{kind} namespace drift")

deploy_spec = deployment.get("spec") or {}
template = deploy_spec.get("template") or {}
labels = (template.get("metadata") or {}).get("labels") or {}
pod = template.get("spec") or {}
containers = [c for c in pod.get("containers", []) if c.get("name") == "mcp-sql"]
require(len(containers) == 1, "expected one mcp-sql container")
if len(containers) == 1:
    container = containers[0]
    require(
        bool(re.fullmatch(r"[^\s]+/mcp/sql(?:@sha256:[a-f0-9]{64}|:[^\s]+)",
                          str(container.get("image") or ""))),
        "mcp-sql container must use the canonical mcp/sql image",
    )
    ports = [p for p in container.get("ports", []) if p.get("name") == "health"]
    require(
        len(ports) == 1 and ports[0].get("containerPort") == 8080,
        "mcp-sql container health port: expected 8080",
    )
    for probe, path in (("readinessProbe", "/readyz"), ("livenessProbe", "/healthz")):
        http = (container.get(probe) or {}).get("httpGet") or {}
        require(http.get("port") == "health" and http.get("path") == path,
                f"{probe} must use {path} on the health port")

service_spec = service.get("spec") or {}
require(service_spec.get("type", "ClusterIP") == "ClusterIP", "mcp-sql must remain internal")
selector = service_spec.get("selector") or {}
require(bool(selector) and all(labels.get(k) == v for k, v in selector.items()),
        "mcp-sql Service must select the Deployment's pods")
ports = service_spec.get("ports") or []
require(
    len(ports) == 1 and ports[0].get("name") == "health" and
    ports[0].get("port") == 8080 and ports[0].get("targetPort") == "health" and
    ports[0].get("protocol", "TCP") == "TCP",
    "mcp-sql Service health port: expected 8080/TCP targeting health",
)
if errors:
    print("\n".join(errors))
    raise SystemExit(1)
print("mcp-sql Deployment/ClusterIP Service contract valid")
PY
then
  pass "mcp-sql manifest contract"
else
  fail "mcp-sql manifest contract"
fi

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
<<<<<<< origin/main
=======
  "deploy/k8s/mcp-sql/deployment.yaml"
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
  "deploy/k8s/mcp-eventbus/ingress.yaml"
)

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
    boundary = ann.get("korenet.cloud/integration-boundary", "")
    # Documented exception boundaries cannot present client certificates:
    # Microsoft Graph webhook validation/notifications and the ChatGPT MCP
    # plugin use their own application-level authentication instead.
    mtls_exempt = boundary in {"microsoft-graph-webhook", "chatgpt-mcp-plugin"}
    if not mtls_exempt and ann.get("nginx.ingress.kubernetes.io/auth-tls-verify-client") != "on":
        bad.append(f"{ns}/{name}: missing auth-tls-verify-client=on")
        continue
    if mtls_exempt:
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
