# PKI issuer CA projection review — mcp-sovereign-signing

## What this proposes

Two artifacts, both **not applied**:

- [SecretProviderClass](pki-issuer.proposal.yaml) — mounts `koreconfigsa`
  secrets `mtls-ca-g3-cert` / `mtls-ca-g3-key` read-only at
  `/var/run/pki-issuer/` using the pod's existing Workload Identity
  (`mcp-brain-sa`, clientID `ec1afaf7-4fd5-4fb3-95e4-4d1fada2ab72`).
- [Deployment merge proposal](pki-issuer.deployment.proposal.yaml) — sets the
  `PKI_ISSUER_*` environment contract and the CSI volume. Image, replicas,
  service account and all unrelated settings are preserved.

## What the tools do

`pki_getIssuerIdentity` (read-only) reports the mounted CA's subject, SKI,
SHA-256 fingerprint and expiry. `pki_issueClientCertificate` signs a supplied
PEM CSR into a leaf client certificate:

- dry-run by default (`dryRun` defaults `true`); signing requires `dryRun=false`
  per call plus `PKI_ISSUER_ENABLED=true`;
- hard SKI guard — signing is refused unless the mounted CA's Subject Key
  Identifier equals `PKI_ISSUER_EXPECTED_CA_SKI`
  (`DD:DD:AD:95:6F:2E:0E:FC:37:94:DB:…`), the deployed KoreNet mTLS CA G3 that
  the `korenet-copilot/korenet-client-mtls` ingress bundle trusts;
- rejects CA:TRUE CSRs (leaf client certs only), forces
  `basicConstraints=CA:FALSE` + `extendedKeyUsage=clientAuth`;
- validity capped at `PKI_ISSUER_MAX_DAYS` (825);
- returns the public certificate PEM + SHA-256 only — never key material;
- CA private key is read from the mounted file, never logged or emitted.

## Privilege being granted

The `mcp-brain` workload identity gains read access to a **root-grade CA
private key**. With it, anyone able to invoke
`pki_issueClientCertificate` on this server can mint client certificates that
the KoreNet mTLS ingresses trust. That is a real credential-issuing capability:
it does not move money and does not bypass the runbook confirmation phrase,
RS256 approval envelope or PNR preflight, but it does widen what this identity
can produce. Review whether the signing server is the right host, or whether a
narrower dedicated issuer identity/service is preferred.

## Prerequisites

1. `koreconfigsa` secrets `mtls-ca-g3-cert` and `mtls-ca-g3-key` exist
   (uploaded 2026-12-12 from `cert-manager/korenet-mtls-ca-g3`; CA fingerprint
   `3C:45:DA:B3:…:FE:D4` verified against the live ingress trust bundle).
2. RBAC: the `mcp-brain` managed identity needs `get` on exactly those two
   secret objects in `koreconfigsa` — provision through the approved access
   path; do not broaden to vault-wide or certificate-signing permissions.
3. Image: the running image must contain `src/pki-issuer.ts` (commit
   `ff39550f3d8`) and the `openssl` binary (added to the Dockerfile in the same
   commit). Deploy the image first, then apply these proposals.
4. CSI driver must be healthy in `korenet-copilot` (already used by other
   workloads).

## Verification after apply

1. `pki_getIssuerIdentity` returns `configured: true`, `skiMatches: true`,
   CA subject `CN=KoreNet mTLS CA G3`.
2. `pki_issueClientCertificate` dry-run on a test CSR returns `csrValid: true`
   and `issued: undefined`.
3. Confirm no tool output or pod log contains `PRIVATE KEY` material.
4. Unsigned probe only — do not exercise `dryRun=false` against a real
   identity without a separately approved issuance request.

## Explicit non-goals

- No trust-bundle change: G3 is already trusted; this does not add anchors.
- No certificate revocation, rotation or CA creation.
- No change to runbook execution gates, RBAC, or agent manifests.
