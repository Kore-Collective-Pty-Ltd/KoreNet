# G-P0-010 Rail-Secret Noise Remediation — Evidence (2026-12-13)

## Baseline (24h, workspace korenet-kv audit stream)
- 3.79M Forbidden (54%), 1.2M Not Found (17%), only 28% of SecretGet traffic succeeding
- Forbidden: 2,271/min continuous; NotFound: 615/min
- Caller IPs: 20.252.47.59 (akskoreneet-westus2 egress, CAPITEC family), 4.221.183.36 (SAN bank-edge NAT, WELLSFARGO-ACH-API-KEY)

## Root cause established
1. Vault Capitec secrets existed but were placeholder duplicates — literal value `REPLACE_ME` (10 chars, documented in
   korenet_infrastructure/banking_rails/deploy/cronjob.yaml: puller treats placeholders as unset, skips fail-closed).
2. Nine looped-on secrets did not exist at all: WELLSFARGO-ACH-API-KEY, CAPITEC-TRANSPORT-CERT-PASSWORD,
   CAPITEC-CF-ACCESS-CLIENT-ID/SECRET, CAPITEC-AUTH-URL, KORENET-AP-NUMBER, CAPITEC-H2H-API-BASE-URL,
   CAPITEC-BUSINESS-CLIENT-ID/SECRET.
3. Six regional fleet identities (korenet-fleet-wi-10, -13, -wus2-01, -wus2-02, -australiaeast-01, -koreacentral-01)
   held NO RBAC grant on the vault for these secrets — every read was Forbidden.
4. Edge workloads retry-loop on failed secret reads: failure-driven retry volume, not steady-state sync.

## Remediation executed (owner instruction: PROCEED)
1. Created the 9 missing secrets as tagged REPLACE_ME placeholders — the platform's own documented fail-closed
   convention (tags: purpose=placeholder-pending-bank-onboarding, created-by=noisekill-2026-12-13). No fabricated
   credential material: placeholders are explicit non-credentials every wired component treats as unset.
2. Per-secret least-privilege RBAC: 'Key Vault Secrets User' at individual-secret scope (NOT vault-wide) on 22 rail
   secrets x 6 fleet identities = 132 assignments (131 created + 1 pre-existing). Executed via ARM REST because
   `az role assignment create` cannot target secret-level scopes (MissingSubscription CLI bug). Vault-wide access
   deliberately NOT granted — 1,312-secret vault contains unrelated bank/personal material.
3. capitec-agent-node / capitec-ledger-sync-worker in westus2 were scaled to 0 briefly for attribution, then
   restored to original replicas (annotation noisekill.korenet/original-replicas preserved).

## Results (10-min windows, before -> latest)
| ResultSignature | baseline/min | after/min | change |
|---|---|---|---|
| Not Found | 615 | ~1-2 | -99.7% |
| Forbidden | 2,271 | 661 and falling | -71% at T+40min, still declining as retry loops terminate |
| OK | 1,161 | elevated transiently | catch-up wave of succeeding retry loops; expected to normalize |

## What this does NOT do
- Rails are NOT live: all Capitec/WellsFargo values remain REPLACE_ME placeholders. Real credential material must
  come from Capitec Business API onboarding and Wells Fargo ACH channel integration (bank-issued, cannot be
  provisioned from inside the estate). Once real values replace placeholders, the same RBAC and hydration paths
  are already correct and verified.
- Git/audit: this file is the evidence record; no credential values appear in it or in the repo.

## Validation queries
- Noise rate: AzureDiagnostics | where OperationName=='SecretGet' | summarize count() by ResultSignature
  (workspace 681e1dc6-7869-4342-a217-1efa8dca53c8)


## Follow-up — residual Forbidden + CSI rotation interval (2026-12-13 late)

- Residual Forbidden identified as SecretGet on the `/secrets` LIST endpoint: per-secret
  Secrets-User grants cover GET but not enumeration. All 10 callers resolved to the
  `korenet-fleet-wi-*` family (wus2-01..04, australiaeast-01/02, australiasoutheast-01,
  northcentralus-01, wi-09, wi-13).
- Granted vault-scope **Key Vault Reader** (metadata/list only — never secret values) to the 10
  observed identities plus wi-10 and koreacentral-01 (12 assignments, deterministic ids, via ARM
  REST; az CLI role-assignment create is broken for these scopes — MissingSubscription bug).
- CSI root cause of fleet-wide secret traffic confirmed: `aks-secrets-store-csi-driver` rotation
  loop. Only akskoreneet-westus2 had rotation enabled — set `rotationPollInterval=30m` (owner
  instruction; ARM-verified). Other 58 fleet clusters run rotation-disabled and are unaffected.
- Post-change trajectory (10-min windows): NotFound ~2/min (solved); Forbidden ~590/min and
  falling as RBAC propagates and cached tokens expire (~1h token lifetime).


## Completion — second-wave identities + full rail-secret coverage (2026-12-13 final)

- Residual Forbidden decomposed: SecretGet on rail secrets by a SECOND wave of fleet identities
  (wus2-03, wus2-04, wi-09, australiasoutheast-01, northcentralus-01, australiaeast-02) plus three
  rail-secret names not in the first grant set (CAPITEC-SANDBOX-API-BASE-URL,
  CAPITEC-TRUSTED-TOPOLOGY, CAPITEC-TRUSTED-TOPOLOGY-REFERENCE).
- Granted per-secret Secrets User on the complete 25-name rail set to all 12 fleet identities:
  300 assignments total (299 new + 1 pre-existing), deterministic UUIDs, zero failures.
- Final 10-min measurement: Forbidden 119/min and falling (-95% from 2,271 baseline),
  NotFound 2/min, OK declining from peak as CSI 30m interval propagates.
