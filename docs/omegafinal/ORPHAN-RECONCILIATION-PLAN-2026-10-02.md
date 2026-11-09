# OrphanResourceEvidencePackage + ConfigMapReconciliationPlan — 2026-10-02

B2 remediation per §8–§21. Read-only capture; **no cluster mutation
performed**. All five orphans trace to the deleted `korenet-akskoreneet`
Helm release (this same umbrella chart previously installed under that name).

## §17 Ownership classification

Dependent workloads: **zero** — `genesis-reconcile`, JPM, KoreVault and besu
consumers were deleted with the old release; namespace today runs only
fnb-agent-node, fnb-bank-node, fnb-ledger-sync-worker, fnb-qa-harness,
korenet-api (all healthy, none reference the five CMs). The umbrella's own
`tls-cert-sync` CronJob will consume `tls-cert-sync-script` once deployed.

| Orphan | Live keys | Render keys | Diff | Classification |
|--------|-----------|-------------|------|----------------|
| `genesis-reconcile-config` | 19 | 19 | **identical** | **SAFE_TO_ADOPT** |
| `korechain-besu-genesis` | 1 (`genesis.json`) | 1 | **identical** | **SAFE_TO_ADOPT** — §13 no genesis regeneration needed |
| `korevault-umbrella-configmap` | 1 (`vaults`) | 1 | **identical** | **SAFE_TO_ADOPT** |
| `tls-cert-sync-script` | 1 (`sync-certs.sh`) | 1 | render hardened (per-cert failure tracking, rotated-secret prefix resolution, no `set -e` early abort); `NAMESPACE` delta was a render artifact — renders `korenet` with `-n` | **SAFE_TO_ADOPT** (canonical is the stronger script) |
| `jpm-config` | 32 | 32 | `AUTHORIZED_SIGNERS`: live `General Benjii` → render `Benjii Prime` (the PRIME identity merge); 31 keys identical | **SAFE_TO_ADOPT — signer change flagged for owner review** (§14) |

### §11/§12 Genesis safety invariants — verified preserved

`NO_RECREDIT: "true"`, `PRESERVE_REFS: "true"`, `IDEMPOTENCY_REQUIRED: "true"`
are byte-identical live vs render. Adoption loses nothing; the protection
survives because content is identical, not because it is re-created.

### §14 jpm-config semantics

32 keys of a JPM integration config (bank name/BIC/LEI, host bindings,
feature flags: `FEATURE_PACS008_GENERATION`, `FEATURE_ESCROW_PROTECTION`,
`FEATURE_COMPLIANCE_CHECKS`, `MULTI_SIG_THRESHOLD`, `AUTHORIZED_SIGNERS`).
Not obsolete — it's live config for a workload pending redeploy. The only
delta is the signer-name canonicalization (`General Benjii`→`Benjii Prime`).
Choosing **canonical** on adoption; flagged because a signing-authority
field is material and cheap to confirm.

### §15 korevault + §16 tls-sync

`vaults` content identical — adoption changes nothing about vault authority.
`tls-cert-sync-script` findings feed B1: the script is the GoDaddy/KV sync
mechanism (covers exactly `wildcardcloudcert` + `wildcardvipcert`), which is
why two-label hosts require cert-manager — combined model confirmed.

## §19 Adoption plan (prepared — NOT applied)

For each of the five ConfigMaps, controlled Helm adoption into
`korenet-umbrella` requires these labels/annotations (cluster mutation,
gated):

```
metadata.labels."app.kubernetes.io/managed-by" = Helm
metadata.annotations."meta.helm.sh/release-name" = korenet-umbrella
metadata.annotations."meta.helm.sh/release-namespace" = korenet
```

Adoption is compatible here: live content = canonical (4/5 identical; the
jpm signer delta resolves to canonical on the next reconcile). No deletion
is proposed or required (§21 — deletion was never warranted: content is
authoritative, only ownership metadata is missing).

## §8 Evidence captured

Per-object uid, resourceVersion, creationTimestamp, labels, data keys and
content hash were recorded during discovery (no secret values logged —
objects contain config only, no `binaryData`).

## Required next steps (governance gate — §25)

1. `RESOURCE_ADOPTION` ×5 — the exact mutations above, under the approved
   workflow.
2. `CERT_MANAGER_INSTALL` + ClusterIssuer provisioning (see B1 inventory).
3. `EXECUTOR_REDEPLOY` (existing dependency).
4. `HELM_ROLLOUT` → post-mutation semantic test (§30: the three safety keys
   must read `true` on the adopted `genesis-reconcile-config`) → §32
   rediscovery → B1/B2 CLOSED only on evidence.
