---
name: testing-korenet-deployment
description: Test KoreNet production deployment wiring end-to-end. Use when verifying Helm umbrella chart integrity, MCP fleet manifests, ingress completeness, Azure DevOps pipelines, deploy scripts, and readiness verification.
---

# Testing KoreNet Production Deployment Wiring

## Overview
KoreNet deploys via Azure DevOps Pipelines (NOT GitHub Actions) using a Helm umbrella chart with 370+ subchart dependencies. Testing covers three deployment waves: MCP Fleet (17 servers), Elite/Apex/Mesh (5 apps), and Teams Apps (2 services).

## Prerequisites
- `shellcheck` for bash script validation
- `yamllint` for pipeline YAML validation
- Python 3 with `pyyaml` for structural parsing
- No cluster access needed — all testing is config/manifest validation

Install if missing:
```bash
sudo apt-get install -y shellcheck
pip install yamllint pyyaml
```

## Key File Locations

| Artifact | Path |
|----------|------|
| Umbrella Chart.yaml | `Infrastructure/helm/korenet-umbrella/Chart.yaml` |
| Umbrella values.yaml | `Infrastructure/helm/korenet-umbrella/values.yaml` |
| Subchart dirs | `Infrastructure/helm/korenet-umbrella/charts/*/` |
| MCP k8s manifests | `deploy/k8s/mcp-*/deployment.yaml` + `service.yaml` |
| MCP ingresses | `deploy/k8s/mcp-ingresses.yaml` |
| ADO pipelines | `pipelines/go-live-*.yml` |
| Deploy scripts | `Scripts/deploy/deploy-*.sh` |
| Readiness script | `Scripts/deploy/verify-production-readiness.sh` |
| Pipeline templates | `pipelines/templates/aks-deploy.yml`, `helm-validate.yml` |

## Testing Approach

All testing is **shell-based** (no GUI recording needed). Run tests via exec tool.

### Test 1: Umbrella Chart Integrity
Verify zero drift between chart dirs on disk and Chart.yaml dependencies:
```bash
DIR_COUNT=$(ls Infrastructure/helm/korenet-umbrella/charts/ | wc -l)
DEP_COUNT=$(grep "^- name:" Infrastructure/helm/korenet-umbrella/Chart.yaml | wc -l)
# Both should be equal (currently 371)
# comm -23 and comm -13 between sorted lists should produce 0 lines
```

### Test 2: MCP Fleet Wiring (17 servers)
For each MCP server, verify:
- `deploy/k8s/mcp-{name}/deployment.yaml` exists
- `deploy/k8s/mcp-{name}/service.yaml` exists
- `mcp-{name}.korenet.cloud` in `mcp-ingresses.yaml`
- Image references `korenetsacr.azurecr.io/mcp/*`
- Namespace is `korenet-copilot`

All 17 servers: korenet, graph, eventbus, runbook-executor, atomic-settlement, control-plane, payments, settlement, ull, koreoracle, postgres, redis, fabric-proxy, github, devin, escrow-smart-contracts, foundry-toolkit.

### Test 3: Ingress Structural Validation
Parse `mcp-ingresses.yaml` with Python `yaml.safe_load_all` and verify each Ingress doc has:
- `spec.rules[].host` set
- `spec.rules[].http.paths[].backend.service.name` set
- `spec.rules[].http.paths[].backend.service.port.number` set
- Host in `spec.tls[].hosts` (TLS coverage)
- `nginx.ingress.kubernetes.io/ssl-redirect` annotation
- No duplicate hosts

### Test 4: Subchart Ingress Template Audit (Critical!)
**This is the most important deployment test.** Cross-reference ALL umbrella values.yaml `ingress.enabled: true` entries against actual `charts/{name}/templates/ingress.yaml` templates:
```python
import yaml, os
umbrella_dir = "Infrastructure/helm/korenet-umbrella"
with open(f"{umbrella_dir}/values.yaml") as f:
    vals = yaml.safe_load(f)
for key, val in vals.items():
    if isinstance(val, dict) and isinstance(val.get('ingress', {}), dict):
        if val['ingress'].get('enabled', False):
            tpl = f"{umbrella_dir}/charts/{key}/templates/ingress.yaml"
            if not os.path.isfile(tpl):
                print(f"BROKEN INGRESS: {key}")
```
**Common pitfall:** Adding ingress config to umbrella values.yaml without creating the template in the subchart. The ingress will silently not render on `helm upgrade`.

### Test 5: Deploy Script Syntax
```bash
shellcheck -s bash Scripts/deploy/deploy-mcp-fleet.sh
shellcheck -s bash Scripts/deploy/deploy-elite-apex-mesh.sh
shellcheck -s bash Scripts/deploy/deploy-teams-apps.sh
shellcheck -s bash Scripts/deploy/verify-production-readiness.sh
```
Expect 0 errors. Warnings are acceptable.

### Test 6: Pipeline YAML Syntax
```bash
yamllint -d relaxed pipelines/go-live-mcp-fleet.yml
yamllint -d relaxed pipelines/go-live-elite-apex-mesh.yml
yamllint -d relaxed pipelines/go-live-teams-apps.yml
python3 -c "import yaml; yaml.safe_load(open('pipelines/go-live-mcp-fleet.yml'))"
```
Expect 0 fatal errors. yamllint warnings are acceptable.

### Test 7: Readiness Verification Script
```bash
bash Scripts/deploy/verify-production-readiness.sh
```
Expect: exit 0, PASS >= 95, FAIL == 0. Covers all 6 categories: MCP servers, Elite/Mesh, Teams, Umbrella deps, Pipelines, Scripts.

### Test 8: Adversarial — Readiness Catches Breakage
Temporarily rename a critical file, run readiness script, verify it reports FAIL, restore:
```bash
mv deploy/k8s/mcp-korenet/deployment.yaml deploy/k8s/mcp-korenet/deployment.yaml.bak
bash Scripts/deploy/verify-production-readiness.sh  # Should exit 1
mv deploy/k8s/mcp-korenet/deployment.yaml.bak deploy/k8s/mcp-korenet/deployment.yaml
bash Scripts/deploy/verify-production-readiness.sh  # Should exit 0
```

## Common Pitfalls

1. **Missing ingress template**: Values.yaml can define `ingress.enabled: true` with hosts, but without `templates/ingress.yaml` in the subchart, nothing renders. Always cross-reference.
2. **Namespace mismatch**: MCP servers use `korenet-copilot`, main services use `korenet`. Mixing them causes silent deploy failures.
3. **Registry path**: MCP images are at `korenetsacr.azurecr.io/mcp/{name}`, not `korenetsacr.azurecr.io/{name}`.
4. **Pre-existing warnings**: `rollout-korenet-api.sh` and `deploy-fastapi-aks.sh` may not be marked executable — these are pre-existing, not from new PRs.
5. **Chart count**: Currently 371 charts. If this changes, update expected counts in tests.

## Azure DevOps Pipeline Pattern
All pipelines follow: `trigger: none`, `pool: KoreNet-Private`, `environment: korenet-production`, service connection `AzureServiceConnection`, multi-cluster support (akskoreneet / australiaeast / southafricanorth).

## Devin Secrets Needed
- None for config/manifest validation testing
- `az login` credentials needed only for live cluster verification (not covered by this testing skill)
