# CertificateControlPlaneInventory — 2026-10-02

B1 discovery per §1–§7 of the blocker-remediation directive. Read-only
discovery only; no cluster mutation performed.

## §4 Determination: architecture = **C — CERT_MANAGER + GODADDY/KV SYNC (combined, deliberate)**

### Evidence

| Component | Mechanism | Coverage | Evidence |
|-----------|-----------|----------|----------|
| `*.korenet.cloud` + apex | GoDaddy PFX → `korenet-kv` `wildcardcloudcert` → `tls-cert-sync` CronJob → secret `wildcardcloudcert-fullchain` | single-label wildcard | `values.yaml` comment: "GoDaddy renewal handled out-of-band (KV re-import + sync)"; `sync-certs.sh` |
| `*.korenet.vip` + apex | GoDaddy PFX → `korenet-kv` `wildcardvipcert` → CronJob → `wildcardvipcert` | VIP hosts | `sync-certs.sh` (syncs exactly 2 certs) |
| two-label hosts: `*.module.korenet.cloud`, `*.kore.`, `*.validators.`, `*.data.`, `*.rpc.` | cert-manager `Certificate` → `azure-sp-issuer` (ClusterIssuer, ACME DNS-01) | NOT coverable by a single-label wildcard | `values.yaml`: "A single-label wildcard does NOT match two-label hosts"; `tls-certificates.yaml`; `rb-standardbank-edge-letsencrypt-001.yaml` (clusterIssuer azure-sp-issuer, DNS-01) |

Rendered ingresses confirm real two-label consumers exist:
`cryptohostservice.module.korenet.cloud`, `korechain.validators.korenet.cloud`,
`korenet.data.korenet.cloud`.

### §3 what `twoLevel.certManagerEnabled` controls

Exactly one resource: `Certificate/twolevel-wildcard-korenet-cloud-tls`
(cert-manager.io/v1, issuerRef `azure-sp-issuer`, dnsNames from
`twoLevel.dnsNames`). Disabling it removes the ONLY TLS source for the
five two-label wildcards — those hosts would serve no certificate.

### Current cluster state (honest)

- `certificates.cert-manager.io` CRD: **absent**; `clusterissuers` type: absent;
  no cert-manager pods. No `azure-sp-issuer` or `letsencrypt-prod` exists.
- TLS secrets in `korenet` ns: **0** (`wildcardcloudcert-fullchain`,
  `wildcardvipcert`, `korenetvip`, `twolevel-wildcard-korenet-cloud-tls` all absent).
- Ingresses cluster-wide: **0** — no live TLS consumer exists today.
- `CURRENT_TLS_VALID` = **N/A — nothing serves TLS yet** (not "valid"; stated
  plainly). No working TLS is at risk: no secret/ingress exists to break.

## B1_REQUIRED_ACTION

**INSTALL_CERT_MANAGER + PROVISION_CLUSTERISSUERS** — the design is not
ambiguous. Sequence for the governed workflow:

1. Install cert-manager (approved version) + verify controller/webhook/
   cainjector/RBAC/leader-election — not merely pod Running.
2. Provision `azure-sp-issuer` (ACME DNS-01, per
   `rb-standardbank-edge-letsencrypt-001`) and `letsencrypt-prod` ClusterIssuers.
3. Umbrella upgrade then renders the twoLabel `Certificate` and cert-manager
   issues `twolevel-wildcard-korenet-cloud-tls`.
4. `tls-cert-sync` CronJob (rendered by the same release) populates the two
   GoDaddy-backed secrets.

§5/§6/§7/§31 notes: installing cert-manager cannot invalidate existing TLS
(there is none); GoDaddy path is untouched — `cloud`/`vip`
`certManagerEnabled: false` stays, so cert-manager never fights the
KV-synced secrets (the exact hazard the values comments describe).
