# Helm Secret Injection -- Canonical Pattern

## TL;DR

Every KoreNet workload's `Deployment` / `StatefulSet` template MUST make
the following critical env vars **non-overridable** from `.Values.env`:

| Env var                                    | Secret key in `korenet-secrets`           |
|--------------------------------------------|-------------------------------------------|
| `SERVICEBUS_CONNECTION_STRING`             | `azure-servicebus-connection-string`      |
| `AZURE_SERVICEBUS_CONNECTION_STRING`       | `azure-servicebus-connection-string`      |
| `ConnectionStrings__ServiceBus`            | `ConnectionStrings__ServiceBus`           |
| `AzureServiceBus__ConnectionString`        | `azure-servicebus-connection-string`      |
| `JWT__SecretKey`                           | `jwt-secret`                              |
| `DATABASE_CONNECTION_STRING`               | `database-connection-string`              |
| `ConnectionStrings__FabricDb`              | `database-connection-string`              |
| `POSTGRES_CONNECTION_STRING`               | `postgres-connection-string`              |
| `KORENET_PG_CONNECTION_STRING`             | `postgres-connection-string`              |
| `ConnectionStrings__PostgresConnection`    | `postgres-connection-string`              |
| `ENCRYPTION_KEY`                           | `encryption-key`                          |
| `HMAC_KEY`                                 | `UNIVERSAL_LICK_HMAC_KEY`                 |
| `AZURE_TENANT_ID`                          | `azure-tenant-id`                         |
| `AZURE_CLIENT_ID`                          | `azure-client-id`                         |
| `AZURE_CLIENT_SECRET`                      | `azure-client-secret`                     |
| `MicrosoftGraph__TenantId`                 | `azure-tenant-id`                         |
| `MicrosoftGraph__ClientId`                 | `azure-client-id`                         |
| `MicrosoftGraph__ClientSecret`             | `azure-client-secret`                     |

## The pattern

```yaml
env:
  # Operator-supplied extras from .Values.env (rendered FIRST so that
  # Kubernetes last-one-wins semantics keep the critical secret-backed
  # env vars below authoritative).
  {{- if and .Values.env (kindIs "slice" .Values.env) }}
  {{- toYaml .Values.env | nindent 12 }}
  {{- end }}
  # Critical secret-backed env vars — always injected regardless of
  # whether .Values.env is set by the operator. Rendered AFTER the
  # operator block so they win the last-one-wins resolution and cannot
  # be shadowed by plaintext values from the operator's values file.
  # This keeps the fail-closed C# services from starting with missing
  # or spoofed credentials.
  - name: SERVICEBUS_CONNECTION_STRING
    valueFrom:
      secretKeyRef:
        name: korenet-secrets
        key: azure-servicebus-connection-string
  - name: JWT__SecretKey
    valueFrom:
      secretKeyRef:
        name: korenet-secrets
        key: jwt-secret
  # ... rest of critical block ...
```

Two invariants:

1. The critical block is **unconditional** — never wrap it in
   `{{- if .Values.env }}` or `{{- if kindIs "slice" .Values.env }}`.
   An operator setting `env: []` or `env: null` in values would otherwise
   strip every critical credential and the fail-closed C# services would
   crash at startup with a misleading error (this was the root cause of
   the Batch B/C/D rollout regressions in late 2025).

2. Operator extras from `.Values.env` are rendered **BEFORE** the critical
   block. Kubernetes env-var precedence is last-one-wins, so rendering the
   critical block LAST makes its entries authoritative: an operator who
   supplies a `SERVICEBUS_CONNECTION_STRING` (or any other critical var) in
   `.Values.env` cannot shadow the secret-backed entry. This is the
   non-overridable contract declared in the TL;DR above. If a local test
   ever needs to substitute a stub value for one of these vars, patch the
   chart template directly — do not rely on values-file overrides.

## CSI (Azure Key Vault) vs inline `env.secretKeyRef`

Two patterns coexist in the Tier A / Tier B chart families:

### Pattern A — Inline-only (Tier B default)

Used by ~311 charts. The operator creates the `korenet-secrets` Secret
out-of-band (via `kubectl create secret`, Azure DevOps, sealed-secrets,
or the `secret-seed` Helm chart). The Deployment pulls from it via
`env.valueFrom.secretKeyRef`. No CSI driver required, no
`SecretProviderClass`.

### Pattern B — CSI-synced + inline fallback (SA modules)

Used by ~17 charts with the `-sa` suffix or similar trust-boundary roles:
`accounts-orchestrator`, `approvals`, `bankserv-sa`, `cases`, `channel-sa`,
`clearing-sa`, `compliance-sa`, `dead-man-switch`, `glcontrol-sa`,
`koreone-card-issuance`, `payments-sa`, `post-genesis-verification`,
`pre-genesis-readiness`, `sentinel-sa`, `teams-integration`, `treasury-sa`,
`visibility-engine-sa`.

These charts:

- Render a `SecretProviderClass` (azure key vault) that sources secrets
  from `koreconfigsa` (Azure Key Vault) using workload identity.
- Mount `secrets-store.csi.k8s.io` at `/mnt/secrets-store`.
- Declare `envFrom: - secretRef: name: <chart>-env optional: true` to
  pull synced k8s Secret values as env vars.
- **Still include inline `env.valueFrom.secretKeyRef` for the critical
  block.** The CSI sync is the rotation mechanism; the inline block is
  the startup-time contract. Both point at the same logical secret store.

The inline block is gated behind
`{{- if .Values.secretProvider.enabled }}` at the volume/envFrom level
BUT the `env:` block with critical secrets is always rendered. If
`secretProvider.enabled=false`, consumers fall through to the inline
pattern and continue to work.

### Pattern C — CSI-only (infrastructure outliers)

Three charts use CSI without an inline critical-secrets block because
their workloads are layer-below application code:

- `korechain-besu` (blockchain node StatefulSet)
- `korechain-blockscout` (block explorer UI, backend + frontend)
- `sentinel-forceclear` (emergency override engine + service)

These are acceptable because they do not use the shared fail-closed C#
startup path that requires inline `secretKeyRef`. Do NOT copy this
pattern for new application charts — use Pattern A (inline-only) or
Pattern B (CSI + inline) instead.

## Verifying a chart

Run the audit script:

```bash
./Infrastructure/helm/audit-secret-pattern.sh
```

It will fail the build if:

- Any chart's `deployment.yaml` / `statefulset.yaml` wraps the critical
  env vars behind `{{- if .Values.env }}`.
- Any chart is missing `SERVICEBUS_CONNECTION_STRING` + `JWT__SecretKey`
  + `DATABASE_CONNECTION_STRING` from its inline env block (unless
  listed in `CSI_ONLY_ALLOWLIST`).
- Any chart's `env:` block puts the critical block BEFORE `.Values.env`
  (would let operator values in `.Values.env` shadow secret-backed ones
  via Kubernetes last-one-wins resolution).

## Background

This skill captures the outcome of three follow-up tasks on PR #4524:

- **Task (a)** — back-ported the always-inject-critical-secrets pattern
  to 70 older Tier B charts (commit `dd65789527`).
- **Task (b)** — sealed the upstream source of the broken
  `sentinel-escalation-config` ConfigMap by (1) adding the
  `sentinel-escalation-seed` Helm chart and (2) refactoring the
  Terraform resource at
  `Infrastructure/terraform/modules/korenet-treasury/main.tf:194` to
  read from repo YAML files instead of hardcoded JSON.
- **Task (c)** — this document, plus the audit script below.
