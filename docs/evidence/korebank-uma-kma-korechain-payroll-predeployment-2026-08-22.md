# KoreBank UMA/KMA/KoreChain Payroll Predeployment Evidence

Status: BLOCKED
Release: `KoreBank_UMA_KMA_KoreChain_Payroll`
System: `korebank.korenet.cloud`
Observed: 2026-08-22T18:48:25.324308+00:00

## Scope and Data Examined

- Release contract: `config/releases/korebank-uma-kma-korechain-payroll.v1.yaml`
- Source bindings: 15 tracked implementation files covering payroll, UMA, KMA,
  KoreBank, treasury, KoreChain, settlement, ledger, custody, compliance, and
  orchestration.
- Live source: read-only `kubectl get deployment,statefulset,daemonset -A`,
  `kubectl get ingress -A`, and `kubectl get node` against context `akskoreneet`.
- Live inventory: 1,575 workloads, 1,074 images, 1,031 ingresses, 308 logical
  cloud nodes, and 34 namespaces.

## Data Limitations and Quality Issues

- The release has not been deployed; no end-to-end payroll transaction was run.
- Source presence and no-placeholder checks do not prove external provider
  certification, bank acknowledgement, settlement finality, or custody balances.
- KoreChain and Ledger are internal-only components for this release and therefore
  are not required to own public ingress hosts.

## Verified Findings

- `korebank.korenet.cloud` has one owner: `default/banking-portal`, with one ready
  endpoint observed during the targeted ownership check. Confidence: High.
- `kcm1.korenet.cloud` has one owner: `default/korenet-kcm1`. Confidence: High.
- All 15 source bindings exist, are non-empty, are outside `.stubs`, and contain no
  configured placeholder markers. Confidence: High.
- Human financial actions remain BPM maker-checker controlled. Infrastructure
  deployment remains runbook-gated with PNR preflight. Confidence: High.
- `RB-KOREBANK-PAYROLL-INGRESS-CONSOLIDATE-001` now implements exact-scope,
  dry-run-first cleanup for the five reviewed collisions with captured rollback.
  It is repository-registered but not yet deployed to the live executor. Confidence: High.
- `RB-KOREBANK-PAYROLL-RELEASE-ROLLOUT-001` now implements a seven-workload,
  immutable-digest rollout with Ready-pod rollback attestation and reverse rollback.
  It is repository-registered but not yet deployed to the live executor. Confidence: High.
- Live shadow rehearsal `001150d7-b7ef-4b39-afd0-d3bedc7c4611` completed at
  2026-08-22T20:27:02.595852+00:00 with `execute=false`. All six obsolete ingress
  deletes passed Kubernetes server-side dry-run and every canonical host returned
  HTTP 200. This rehearsal is superseded by the added Argo desired-state gate:
  cleanup now blocks while an obsolete ingress remains desired. Confidence: High.
- Superseding live preflight `d07dde31-ae14-4fe4-83a9-b04a1a8bf547` failed closed
  at 2026-08-22T20:35:28.125175+00:00 before deletion because
  `korenet-umbrella/korenet-akskoreneet-compliance` and
  `korenet-umbrella/korenet-akskoreneet-treasury` remain in Argo desired state.
  This is the expected current blocker. Confidence: High.
- `RB-CONSOLIDATED-PAYROLL-REALISE-ACCOUNTS-TODAY-V1` is registered but explicitly
  non-executable pending a reviewed dispatcher and tests. Confidence: High.

## Calculated Results

- Required public hosts: 7.
- Exclusively owned hosts: 2.
- Hosts with ownership collisions: 5.
- Formula: collision count = count of required hosts with more than one distinct
  `namespace/ingress` owner.

## Patterns and Anomalies

| Host | Observed owners | Canonical target | Backend endpoints |
|---|---|---|---:|
| `compliance.korenet.cloud` | `default/compliance`; `korenet/korenet-akskoreneet-compliance`; `korenet-umbrella/korenet-akskoreneet-compliance` | `default/compliance` | 1; 0; 0 |
| `kma.korenet.cloud` | `default/kma`; `korenet/kma` | `korenet/kma` | 10 each |
| `settlements.korenet.cloud` | `default/settlements-dashboard`; `korenet/settlements-dashboard` | `korenet/settlements-dashboard` | 1 each |
| `treasury.korenet.cloud` | `default/treasury-dashboard`; `korenet-umbrella/korenet-akskoreneet-treasury` | `default/treasury-dashboard` | 1; 0 |
| `uma.korenet.cloud` | `default/uma`; `korenet/uma` | `korenet/uma` | 1 and 2 |

Each collision is on path `/` with `Prefix` matching. NGINX can select the oldest
owner, so healthy endpoints do not remove the split-brain routing risk.

### Rollback Image Attestations

| Workload | Ready-pod rollback image ID | Deployment digest-pinned |
|---|---|---|
| `default/kcm1-frontend` | `korenetsacr.azurecr.io/korenet/kcm1-frontend@sha256:87e62d63bf0e54da6c2608dd370fa26acc4c382f81ae7396e113c8d62e0c94b0` | Yes |
| `default/banking-portal` | `korenetsacr.azurecr.io/banking-portal@sha256:dcdad2f6a37ac8476aa272888a97cb2f4ec9e16bb6e8025957665348314777fe` | Yes |
| `default/compliance-dashboard` | `korenetsacr.azurecr.io/compliance-dashboard@sha256:366c3b81e6bb1f451745e477935fcef6a868b24445a619c44479b029a05af008` | No |
| `default/treasury-dashboard` | `korenetsacr.azurecr.io/treasury-dashboard@sha256:528e3b841847584cbc321ba6e1af3eb076ab01e5b2ee71b11d92918e86b4735c` | No |
| `korenet/kma` | `korenetsacr.azurecr.io/admin-portal@sha256:f2ff7e672547784501e914ccf4e97abaec90dcddd06ec7576ed337b23d778e87` | No; legacy alias drift, rollback-only |
| `korenet/settlements-dashboard` | `korenetsacr.azurecr.io/korenet-api@sha256:5d4452d2b77dedbacb0bc51ec255bea064922d2b5751a99f7c837f2b9d6838da` | No |
| `korenet/uma` | `korenetsacr.azurecr.io/uma@sha256:effcdec50ce0eee341a0621d7737790ea479d4089fea11597f39018e9ea393a7` | No |

## Inferences

- Healthy services, not management labels alone, determine the immediate canonical
  owner. The Argo-tracked compliance and treasury ingresses currently reference
  absent services and must not become traffic winners. Confidence: High.

## Unknowns and Additional Data Required

- Immutable image digests for the complete release workload set.
- Successful end-to-end payroll validation evidence, including approval,
  treasury funding, settlement, ledger reconciliation, and compliance outcomes.
- External UMA.me connectivity and stablecoin/custody provider acknowledgements.
- A reviewed deletion set and rollback snapshots for every obsolete ingress.
- A live executor image containing the two new repository-registered handlers.
- An immutable Argo pin containing the already-disabled compliance/treasury HTTP
  ingresses, synced successfully so those resources disappear from Application status.
- Approved target image digests for all seven fixed rollout workloads. Ready-pod
  rollback digests are recorded above; KMA's legacy `admin-portal` digest is accepted
  by the handler as rollback-only and cannot be selected as a new target image.

## Methodology and Calculations

1. Captured a fresh read-only AKS inventory with
   `Scripts/generate_omegafinal_software_inventory.py`.
2. Validated the inventory hash and release contract with
   `Scripts/verify_korebank_payroll_release.py`.
3. Independently queried release-scope ingress rules, ownership metadata, services,
   and endpoint counts.
4. Compared each observed owner set with the canonical owner in the release contract.

## Concise Conclusion

The implementation contract and validation pipeline are ready, but the release is
not deployable. Five confirmed ingress collisions must be removed through a reviewed,
PNR-gated cleanup runbook, followed by a fresh inventory capture and end-to-end payroll
validation. No live resources or financial state were changed during this preflight.