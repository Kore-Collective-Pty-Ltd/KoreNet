# Credential Hygiene & Access Dead Ends — Vault Re-init Session (2026-09-29)

No secret values are reproduced in this document. Names, locations, and rotation
recommendations only.

## New credentials created (properly archived this time)

| Material | Stored at | Access |
|---|---|---|
| Vault root token (`hvs.*`) | k8s `vault-keys` secret, `kip-system` ns + AKV `kip-vault-seal`/`vault-root-token` | cluster-admin only (verified: no RoleBindings in `kip-system`; no workload SA can read it) |
| Vault recovery keys (5 of 5, threshold 3) | `vault-keys` secret + AKV `kip-vault-seal`/`vault-recovery-keys` | same |

## Deleted placeholders

- `KORENET-VAULT-TOKEN` in `koreconfigsa` — deleted 2026-09-29 (soft-delete,
  recoverable for retention period). Confirmed it was `openssl rand -hex 32`
  output from `fix-authentication.sh`, never a live token.
- `KORENET-VAULT-TOKEN` in `korenet-kv` — **deletion pending**, caller lacks
  delete RBAC. Owner action required. Inert placeholder; no urgency beyond hygiene.
- **Do not** write the live root token to `koreconfigsa`/`korenet-kv` — all
  consumers authenticate via Kubernetes auth roles, not stored tokens.

## Rotation list — credentials that appeared in session transcripts or were used

Rotate at next convenient window; none are known-compromised, all were handled
without display but appeared in command channels:

1. `korenet-admin` SQL credentials (tested against `koresql`, `api-serverb`,
   `korenet-sql-san-prod`) — source: `korenet-validators` k8s secret.
2. Postgres `postgres-connection-string` in `korenet-secrets` (used read-only
   for `railsync.canonical_payment` verification).
3. AAD workload-identity federated credential on `korenet-api` SA — no rotation
   needed (short-lived tokens), but note it can read `koresql0001/KoreNetLedgerDb`.
4. `SENTINEL_BEARER` (used for PNR status probes) — rotate on normal schedule.
5. Wise API token used by the VALE bridge scripts — rotates per Wise policy.

## Access dead ends (verified unreachable — document, don't retry blindly)

| Store | Blocker |
|---|---|
| `api-serverb`/`api-database` | Private-endpoint island on `apinVnet`; no peerings, no VMs, no pod path. SQL-auth only (AAD rejected). |
| `koresql` (tenant e6be3166) | `korenet-admin` SQL auth fails; AAD principal not provisioned. |
| `koresql0001` DBs `KoreNet`, `KoreData`, `SentinelDb` | workload identity not granted on those DBs (only `KoreNetLedgerDb`). |
| `kore-sovereign-seal`, `kv-edge-*` vaults | RBAC-denied to operator principal. |
| `test`, `Koresa01` VMs | locked by stale Run Command executions at sweep time. |

## vault-keys RBAC audit

- Zero RoleBindings in `kip-system`; only `cluster-admin` holders can read
  `vault-keys`. SAs `vault`, `lick-controller`, `ull-api`, `cert-manager`
  (all namespaces tested) → denied. Correct posture.
- Kubernetes auth roles bound: `korenet`, `sentinel`, `ull`, `korechain`,
  `lick` (cert-manager@kip-system + cert-manager@cert-manager).

## Rollback snapshots (retain until post-reinit soak confirmed)

`vault-reinit-backup-{6552c25b,ebf3b2ac,5845b0a2}-20260929` in
`MC_korenetprod_akskoreneet_eastus` — full pre-wipe raft disks.
