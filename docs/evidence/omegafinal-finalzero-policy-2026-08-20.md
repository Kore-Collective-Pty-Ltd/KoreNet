# OmegaFinal Final-Zero Policy Evidence - 2026-08-20

Status: BLOCKED_PENDING_GOVERNED_KEY_VAULT_PROVISIONING

## Reviewed release behavior

- Runtime baseline: `37943941c0557a2171c3a0e74793d6d98b314b6f` (PR #6594).
- KCM1 production rendering is enabled and uses immutable digest `sha256:ba13189ed31c818e561d85daf6dc68d64a1e7935908bee15cff361544574f292`.
- Fleet persona workloads use Kubernetes pull secret `acr-secret`.
- Banking uses the dedicated `banking-portal-access-policy` Secret synchronized by Azure Key Vault CSI.

## Banking policy values

The approved-source policy is:

- `BANKING-AUTHORIZED-EMAILS`: `@korenet.cloud,bryan@korenet.cloud`
- `BANKING-WHITELISTED-IPS`: `127.0.0.1`

Supporting sources:

- `services/banking-portal/k8s.yaml` defines both exact values.
- The retained healthy Banking ReplicaSet has matching value lengths and SHA-256 hashes.
- `services/banking-portal/app.py` applies email authorization independently for M365 session, JWT, and mTLS paths. The IP allowlist is only a network gate for the fallback trusted-header path.
- `0.0.0.0/0` is rejected and must not be restored.

## Required Key Vault objects

Vault: `koreconfigsa`

- `BANKING-AUTHORIZED-EMAILS`: MISSING
- `BANKING-WHITELISTED-IPS`: MISSING
- `teams-webhook-url`: PRESENT

The missing objects must be created by a fixed-scope, PNR-gated, approval-envelope runbook. Direct Azure CLI or Kubernetes mutation is prohibited because it would bypass the repository audit boundary.

## Release gate

Do not execute `RB-ARGO-APPSET-MULTICLUSTER-RELEASE-001` until both missing Key Vault objects exist and metadata-only verification passes. The release must retain exact-baseline, strict-decrease, final-zero, and automatic rollback gates.
