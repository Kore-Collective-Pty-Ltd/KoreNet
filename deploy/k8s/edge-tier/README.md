# KoreNet edge-tier deployment pack

Edge-tier KoreNow connectivity per bank. The five platform modules —
**KoreRouter, KoreOrchestrator, KoreOracle, KoreID, KorePassport** — run in the
core `korenet`/`default` namespaces. This pack renders the same five workloads
into a per-bank edge namespace (`bank-<bic>`, e.g. `bank-sbzazajj`,
`bank-sdsbszmb`) so a bank's edge namespace carries the connectivity surface.

**Manifests only. Nothing here is applied to a cluster by this pack.**

## Files

| File | Purpose |
|---|---|
| `edge-tier.template.yaml` | One parameterized multi-doc manifest (15 docs: ServiceAccount + Deployment + Service per service). Tokens: `${NAMESPACE}`, `${BIC}`, `${WORKLOAD_IDENTITY_CLIENT_ID}`. |
| `render.ps1` | Substitutes tokens and writes a rendered manifest. Never runs kubectl. |
| `rendered/<bic>/` | Render output directory (created by the script). |

## Edge deltas vs the core module manifests

- `replicas: 1` (edge footprint; core runs 2).
- `envFrom` → `secretRef: korenet-secrets` with `optional: true` — edge
  namespaces may not carry the full secret; pods still get the SA and probes
  even if the secret is absent.
- Labels `korenet.io/edge-tier: "true"` and `korenet.io/bic: "<BIC>"` on every
  resource and pod template.
- Probes (`/health/live`, `/health/ready`), securityContext (non-root,
  readOnlyRootFilesystem, drop ALL), resources, topology spread and prometheus
  scrape annotations are preserved verbatim from the module `k8s.yaml` files.

## Render

```powershell
cd deploy/k8s/edge-tier

# Minimal — namespace defaults to bank-<bic>, workload-identity annotation omitted
./render.ps1 -Bic SBZAZAJJ

# Full — explicit namespace and workload-identity client ID
./render.ps1 -Bic SDSBSZMB `
    -WorkloadIdentityClientId "<managed-identity-client-id-guid>"
```

Output: `rendered/<bic>/edge-tier-<bic>.yaml`, plus a printed apply command.

## Prerequisites (per `bank-<bic>` namespace) — before any apply

Each edge namespace must have **one** of the following satisfied before the
rendered manifest is applied:

1. **`korenet-secrets`** present in the namespace — the envFrom is
   `optional: true`, so pods start without it, but the services will lack
   their core configuration and will not be functional.
2. **Workload-identity binding** — if the bank has a dedicated managed
   identity, pass its client ID via `-WorkloadIdentityClientId` at render
   time so the ServiceAccounts carry
   `azure.workload.identity/client-id`. If omitted, the annotation is left off
   and the pods run without a federated identity (connectivity will be
   limited).

The namespace itself, RBAC, NetworkPolicy and ImagePullSecret for
`korenetsacr.azurecr.io` are provisioned by the bank-onboarding runbook, not
by this pack.

## Apply — governed runbook action

Deploying into a `bank-<bic>` namespace is a **governed, audited runbook
action — not to be applied ad hoc**. Only after the runbook authorises it:

```powershell
kubectl apply -f rendered/<bic>/edge-tier-<bic>.yaml
```

Then verify (read-only):

```powershell
kubectl -n bank-<bic> get deploy,po,svc -l korenet.io/edge-tier=true
kubectl -n bank-<bic> get sa -l korenet.io/edge-tier=true
```

## Notes

- No secrets are stored in this pack — `korenet-secrets` is referenced by
  name only and marked optional.
- This pack declares connectivity workloads only; it performs no money
  movement, settlement, or ledger operations.
