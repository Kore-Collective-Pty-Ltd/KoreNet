# KoreNet Read-Only Register Fix - Complete Strategy v777

## Executive Summary

**Objective:** Fix 477 ingress hosts across 3 categories with **zero disruption** to 372 LIVE hosts.

| Category | Count | Root Cause | Fix Strategy | Est. Time |
|----------|-------|-----------|--------------|-----------|
| **Stub-Images** | 104 | Wrong base images (nginx, african-ai-engine) in prod | Replace with real service images via `kubectl set image` | 5-10 min |
| **Missing Services** | 102 | Services deployed but dark/crashing (no reads in register) | Fix configs, add health checks, ensure readiness | 15-20 min |
| **Shadowed Ingresses** | 99 | Multiple ingresses per host (2-7 copies) pointing to wrong backends | Delete duplicates, keep canonical 1 per host | 5-10 min |
| **LIVE + Healthy** | 372 | ✓ Already working | **Do not touch** | N/A |
| **TOTAL** | **577** | | | |

---

## Architecture & Risk Model

### Current State: 3 Categories of Breakage

```
Cluster Ingresses (549 total - all LIVE)
├─ 104 STUB-IMAGES [BROKEN - wrong base images]
│  ├─ 56 bank-edge connectors (nginx:1.27-alpine → edge-gateway-*:77.7.40)
│  └─ 48 portal/dashboard hosts (african-ai-engine:2.0.3 → service-specific:77.7.40)
├─ 102 MISSING/DARK [BROKEN - services not responding]
│  ├─ 6 genuinely missing (admin-backend, cardgateway, etc.)
│  └─ 97 existing but crashing or not registered
├─ 99 SHADOWED [DEGRADED - 2-7 duplicate ingresses per host]
│  ├─ Each host has 1 canonical (working) + 2-7 duplicates (wrong backends)
│  └─ Router may hit wrong ingress, poor reliability
└─ 372 LIVE [✓ HEALTHY - do not change]
```

### Risk Zones

```
HIGH RISK (104 stubs):
  - Replacing wrong base images → services may fail to start
  - But: container pull will get right image, old nginx still in history
  - Mitigation: kubectl rollout undo if needed
  
MEDIUM RISK (102 missing/dark):
  - Creating new deployments → new pods will scale up
  - Creating new services → may conflict with existing
  - Mitigation: check for existing deployment first; update if exists
  
LOW RISK (99 shadowed):
  - Deleting duplicate ingresses → routing becomes clear
  - But: canonical ingress still exists and working
  - Mitigation: verify keep-ingress is healthy before deleting
  
ZERO RISK (372 live):
  - No changes → no risk
  - Validation: confirm metrics unchanged post-execution
```

---

## Three-Phase Execution Plan

### PHASE 1: Replace 104 Stub Images (5-10 minutes)

**Goal:** Replace broken base images with correct service images.

**Bank-Edge Stubs (56 replacements):**
```
edge-abn-amro-westeurope:          nginx:1.27-alpine         → korenetsacr.azurecr.io/edge-gateway-abn-amro:77.7.40
edge-absa-southafricanorth:        nginx:1.27-alpine         → korenetsacr.azurecr.io/edge-gateway-absa:77.7.40
edge-bank-of-america-eastus:       nginx:1.27-alpine         → korenetsacr.azurecr.io/edge-gateway-bofa:77.7.40
... (53 more)
```

**Portal/Dashboard Stubs (48 replacements):**
```
admin-portal:                      african-ai-engine:2.0.3  → korenetsacr.azurecr.io/admin-portal:77.7.40
africa-dashboard:                  african-ai-engine:2.0.3  → korenetsacr.azurecr.io/africa-dashboard:77.7.40
sentinel-dashboard:                african-ai-engine:2.0.3  → korenetsacr.azurecr.io/sentinel-dashboard:77.7.40
... (45 more)
```

**Execution:**
```bash
# Parallel replace (20 workers)
for deployment in $(cat stubs_list.txt); do
  kubectl set image deployment/$deployment $deployment=<new-image>:77.7.40 -n korenet --record &
done
wait

# Verify (all pods should be Running)
kubectl get deployments -n korenet -l type=stub
kubectl rollout status deployment/<stub-name> -n korenet
```

**Validation:**
- ✓ All 104 pods in Running state
- ✓ No ImagePullBackOff errors
- ✓ Ready replicas = Desired replicas for each deployment

**Rollback (if needed):**
```bash
kubectl rollout undo deployment/<stub-name> -n korenet
```

---

### PHASE 2: Fix 102 Missing/Dark Services (15-20 minutes)

**Goal:** Bring 102 services online and into the register.

> **Inventory guardrail:** do **not** blindly scaffold the six hosts listed below. Repo reconciliation now shows that `admin-backend`, `cardgateway`, `correspondence`, `database-api`, and `security` already have canonical source ownership in the repository, while `virtualcards` has source ownership but remained cluster-blocked in the May 2026 duplicate-host audit. Run `python Scripts/audit_korenet_readonly_register.py --strict` and consult `docs/ops/korenet-readonly-register-inventory-2026-06-02.json` before creating new manifests.

**Category A: 6 Genuinely Missing Services**

Need new deployments + services + ingresses:
```
admin-backend      → korenetsacr.azurecr.io/admin-backend:77.7.40       (port 3000)
cardgateway        → korenetsacr.azurecr.io/cardgateway:77.7.40         (port 8080)
correspondence     → korenetsacr.azurecr.io/correspondence:77.7.40      (port 3000)
database-api       → korenetsacr.azurecr.io/database-api:77.7.40        (port 5432)
security           → korenetsacr.azurecr.io/security:77.7.40            (port 8080)
virtualcards       → korenetsacr.azurecr.io/virtualcards:77.7.40        (port 8080)
```

**Updated interpretation after repo reconciliation:**
- `admin-backend`, `cardgateway`, `correspondence`, `database-api`, and `security` should be treated as **source-owned but dark/misrouted** until proven otherwise.
- `virtualcards` remains the only host in this set with an explicitly documented cluster-side ownership gap, and even that host already has release ownership in `Infrastructure/helm/releases/korevirtualcardmanager.yaml`.
- Therefore, the first safe slice is inventory + audit + ownership normalization, not six unconditional scaffold creations.

**Execution:**
```bash
# Create deployment
kubectl create deployment admin-backend --image=korenetsacr.azurecr.io/admin-backend:77.7.40 -n korenet

# Create service
kubectl expose deployment admin-backend --type=ClusterIP --port=3000 -n korenet

# Create ingress (via manifest)
cat <<EOF | kubectl apply -f -
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: admin-backend
  namespace: korenet
spec:
  rules:
  - host: admin-backend.korenet.cloud
    http:
      paths:
      - path: /
        pathType: Prefix
        backend:
          service:
            name: admin-backend
            port:
              number: 3000
EOF
```

**Category B: 97 Existing but Dark/Crashing Services**

Check deployment status → fix or update image:
```bash
# Get existing deployment
kubectl get deployment/<service-name> -n korenet

# If exists but crashing:
kubectl logs deployment/<service-name> -n korenet --tail=50

# Likely fixes:
# 1. Update image to 77.7.40
kubectl set image deployment/<service-name> <container>=<new-image>:77.7.40

# 2. Add resource requests/limits (if missing)
kubectl set resources deployment/<service-name> --requests=cpu=100m,memory=128Mi

# 3. Add health checks
kubectl patch deployment/<service-name> -n korenet -p '{"spec":{"template":{"spec":{"containers":[{"name":"<name>","livenessProbe":{"httpGet":{"path":"/health","port":8080},"initialDelaySeconds":30}}]}}}}'

# 4. Scale if needed
kubectl scale deployment/<service-name> --replicas=2 -n korenet
```

**Validation:**
- ✓ All 102 services in Namespace + register
- ✓ kubectl get endpoints shows all 102 with Ready addresses
- ✓ Ingress hostnames all resolve via DNS
- ✓ 372 LIVE services metrics unchanged (confirmation via Prometheus)

---

### PHASE 3: Dedup 99 Shadowed Ingresses (5-10 minutes)

**Goal:** Delete duplicate ingresses, keep 1 canonical per host.

**Example: Host `acquisition-bond.korenet.cloud`**

Current state (3 ingresses):
```
korenetprod/acquisition-bond      → ✓ KEEP (Service: korenetprod/acquisition-bond, port 8080, HEALTHY)
default/acquisition-bond          → ✗ DELETE (old stub, shadows canonical)
korenet/acquisition-bond-old      → ✗ DELETE (duplicate from migration)
```

**Execution:**
```bash
# For each host with duplicates:

# 1. Verify canonical is healthy
kubectl describe ingress acquisition-bond -n korenetprod | grep -A 5 "Backend:"

# 2. Delete duplicates
kubectl delete ingress acquisition-bond -n default
kubectl delete ingress acquisition-bond-old -n korenet

# 3. Verify DNS still resolves
nslookup acquisition-bond.korenet.cloud

# 4. Test connectivity
curl -k https://acquisition-bond.korenet.cloud/health
```

**All 99 Hosts to Dedup:**
```
acquisition-bond-grpc.korenet.cloud
acquisition-bond.korenet.cloud
activation.korenet.cloud
... (96 more)
```

**Validation:**
- ✓ Exactly 1 ingress per host
- ✓ All canonical ingresses have correct backends
- ✓ All routes resolve + respond (curl test)
- ✓ Total ingress count decreased from ~450 to ~372

---

## Execution Workflow

### Prerequisites
```bash
# 1. Verify cluster connectivity
kubectl cluster-info
kubectl auth can-i create deployments --all-namespaces

# 2. Save baseline metrics
kubectl top nodes > baseline_nodes.txt
kubectl top pods --all-namespaces > baseline_pods.txt
kubectl get ingress --all-namespaces > baseline_ingresses.txt

# 3. Check ACR access
az acr repository list --name korenetsacr --output table | head -20
```

### Execution (Sequential, with Validation Gates)

```bash
# Show plan
./fix-korenet-register.ps1 -Phase plan

# PHASE 1: Replace 104 stubs
./fix-korenet-register.ps1 -Phase phase1 -Parallelism 20
# Validation gate: Wait for all 104 pods Ready
kubectl wait --for=condition=ready pod -l type=stub -n korenet --timeout=300s

# PHASE 2: Fix 102 missing/dark services
./fix-korenet-register.ps1 -Phase phase2 -Parallelism 20
# Validation gate: Verify 102 in register + 372 LIVE unchanged
kubectl get endpoints --all-namespaces | grep -c "10\."

# PHASE 3: Dedup 99 ingresses
./fix-korenet-register.ps1 -Phase phase3 -Parallelism 20
# Validation gate: Check ingress count and routing
kubectl get ingress --all-namespaces | wc -l

# Final validation
./fix-korenet-register.ps1 -Phase validate
```

### Parallel Execution (Recommended)

```bash
# Execute all 3 phases with parallelism=20
./fix-korenet-register.ps1 -Phase all -Parallelism 20

# Monitor progress in separate window
watch -n 5 'kubectl get pods --all-namespaces | grep -c Running'
watch -n 5 'kubectl get ingress --all-namespaces | wc -l'
```

---

## Validation & Rollback

### Validation Checklist

**Post-Phase-1 (Stubs):**
- [ ] All 104 stubs deployed without ImagePullBackOff
- [ ] Pod readiness: Ready replicas = Desired replicas
- [ ] No CrashLoopBackOff in logs
- [ ] kubectl get pods -n korenet | grep -v Running (should be empty or 372 LIVE only)

**Post-Phase-2 (Missing Services):**
- [ ] 102 services online: `kubectl get endpoints --all-namespaces | wc -l`
- [ ] All 102 have Ready addresses (no Pending)
- [ ] 372 LIVE services metrics stable (no error rate increase)
- [ ] DNS resolves all 102 new hosts

**Post-Phase-3 (Ingresses):**
- [ ] Total ingress count: `kubectl get ingress --all-namespaces | wc -l` ≤ 372
- [ ] No duplicate hosts: `kubectl get ingress --all-namespaces -o jsonpath='{.items[*].spec.rules[0].host}' | tr ' ' '\n' | sort | uniq -d` (empty)
- [ ] All ingresses have backends: `kubectl get ingress --all-namespaces -o jsonpath='{.items[*].spec.rules[0].http.paths[0].backend.service.name}'` (no nulls)

### Rollback Procedures

**Rollback Phase 1 (individual stubs):**
```bash
kubectl rollout undo deployment/<stub-name> -n korenet
kubectl rollout status deployment/<stub-name> -n korenet
```

**Rollback Phase 2 (remove new services):**
```bash
# Delete new service
kubectl delete service admin-backend -n korenet

# Delete new deployment
kubectl delete deployment admin-backend -n korenet

# Delete new ingress
kubectl delete ingress admin-backend -n korenet
```

**Rollback Phase 3 (restore deleted ingresses):**
```bash
# Restore from kubectl etcd history (if available)
# OR re-apply from backup manifest:
kubectl apply -f deleted_ingresses_backup.yaml
```

---

## Timeline & Dependencies

```
T+0:    PHASE 1 START (Replace 104 stubs)
        ├─ 0-2 min:   Parallel kubectl set image (104 deployments)
        ├─ 2-5 min:   Pods pulling/starting new images
        ├─ 5-10 min:  Readiness checks + validation
        └─ T+10:      PHASE 1 COMPLETE ✓

T+10:   PHASE 2 START (Fix 102 missing/dark)
        ├─ 0-5 min:   Create 6 new services
        ├─ 5-15 min:  Fix 97 existing services (configs, health checks)
        ├─ 15-18 min: All services online + in register
        └─ T+28:      PHASE 2 COMPLETE ✓

T+28:   PHASE 3 START (Dedup 99 ingresses)
        ├─ 0-5 min:   Delete 2-7 duplicate ingresses per host
        ├─ 5-8 min:   Verify canonical ingresses healthy
        └─ T+36:      PHASE 3 COMPLETE ✓

T+36:   FINAL VALIDATION
        ├─ 0-2 min:   Metrics check (vs. baseline)
        ├─ 2-5 min:   Connectivity tests (curl, nslookup)
        └─ T+41:      ✓ ALL DONE
```

**Total Time:** ~45 minutes from start to full completion + validation.

---

## Files & Artifacts

Generated during execution:

1. **phase1-fix-stubs.py** - Parallel stub image replacement (104 deployments)
2. **phase2-fix-missing-services.py** - Service creation + config fixes (102 services)
3. **phase3-dedup-ingresses.py** - Ingress deduplication (99 hosts)
4. **fix-korenet-register-comprehensive.py** - Master orchestration script
5. **fix-korenet-register.ps1** - PowerShell execution wrapper
6. Validation logs: `/tmp/phase[1-3]_results_*.json`

---

## Next Steps

1. **Review & Approve Plan**
   ```bash
   ./fix-korenet-register.ps1 -Phase plan
   ```

2. **Execute All Phases**
   ```bash
  ./fix-korenet-register.ps1 -Phase all -Parallelism 20
   ```

3. **Monitor Progress**
   ```bash
   watch -n 5 'kubectl get pods --all-namespaces --no-headers | grep -c Running'
   watch -n 5 'kubectl get ingress --all-namespaces | wc -l'
   ```

4. **Validate Results**
   - Check Phase 1: All 104 stubs Running
   - Check Phase 2: All 102 services Ready + responding
   - Check Phase 3: Ingress deduplication complete
   - Confirm: 372 LIVE hosts unchanged

5. **Document Completion**
   - Archive validation logs
   - Update runbooks (if needed)
   - Notify teams

---

## Support & Escalation

| Issue | Resolution |
|-------|-----------|
| Stub not pulling new image | Check ACR auth: `az acr login --name korenetsacr` |
| Service creation fails | Check namespace exists: `kubectl create ns <ns>` |
| Ingress deletion fails | Verify no finalizers: `kubectl edit ingress <name> -n <ns>` |
| Metrics anomaly after Phase 2 | Roll back individual service: `kubectl rollout undo` |
| DNS not resolving new hosts | Wait 5-10 min for TTL refresh, then `nslookup` again |

---

## Document History

- **v777** (2025-02-28): Final comprehensive strategy with all 3 phases detailed
- **Time to Execute:** ~45 minutes
- **Risk Level:** LOW (with proper validation gates)
- **Impact:** 477 hosts fixed | 372 LIVE hosts unaffected
