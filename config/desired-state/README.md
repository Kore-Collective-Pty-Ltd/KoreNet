# Desired State Manifests (DSM corpus)

Declarative desired-state inputs for `KoreNet.OmegaEngine/DesiredState/` —
the machinery that makes OmegaConvergence (Ω07) and OmegaTranscendental (Ω01)
verifiable. These files are the input to `DesiredStateEvaluator.Evaluate` /
`DesiredStateComparator.Compare`: a manifest declares what should exist, an
`ActualStateSnapshot` (parsed from `kubectl get deploy -o json`) records what
does exist, and the comparator emits a deterministic `DivergenceReport`.

## Model

Each file is one `DesiredStateManifest` (JSON, field names match the C#
record 1:1 — `KoreNet.OmegaEngine/DesiredState/DesiredStateManifest.cs`):

- `ManifestId` — `dsm-<scope>-<scopekey>-vN`
- `Scope` — Global | Region | Country | Bank | Node | Workload | Fabric |
  LedgerConnector | Vault | SettlementCorridor | OmegaCapability
- `ScopeKey` — e.g. `aks-korenet-banks-southafricanorth/korenet`
- `Version` — **integer** (`int` on the record; `1` == v1.0.0)
- `IssuedAtUtc`, `IssuedBy`
- `Components[]` — `{Name, Kind, Namespace, MinReplicas, MaxReplicas,
  Required, Metadata}` with optional `ExpectedImage` (null = do not assert)
- `Kind` ∈ Deployment | HelmRelease | ConfigMap | ServiceBusEntity | CronJob |
  StatefulSet | Service | Ingress

## Semantics — read before editing

- `Required: true` — must exist and satisfy replica bounds; absence or drift
  reports `Diverged`.
- `Required: false` — tracked; absence is reported in `MissingComponents`
  but does **not** flip the verdict. *Drift on a present component counts
  regardless of Required.*
- **`Metadata` is assertion space, not annotation space.** Every key in a
  component's `Metadata` must exist in the observed component's metadata
  (which today contains only `container.count` and `label.*` facts emitted by
  `ActualStateSnapshot.FromKubectlDeploymentsJson`), and a non-empty expected
  value must match exactly. Any other key → `missing metadata key` drift.
  Keep `Metadata` empty unless you are asserting a fact the snapshot parser
  actually produces.
- Provenance and planning notes live in the sibling `Baseline` object
  (manifest- and component-level). `Baseline` does not bind to the record —
  the deserializer ignores it and the comparator never sees it. This is where
  `observedImage`, `edgeDeployment: "absent"`, `scaledToZero`, `knownDegraded`
  and source citations belong.

## Baseline rule

v1 manifests are **brownfield baselines**: the verified live inventory of
2026-11-02 (captured against `aks-korenet-banks-southafricanorth` before the
session RBAC grant lapsed; corroborated by
`docs/omegafinal/ACTUAL-STATE-REDISCOVERY-SAN-2026-10-06.md` — 231/231
deployments ready in `korenet` ns) is the desired state.

Known drift is recorded, not asserted:

- The `pattern-hotfix` image substitution (`lickcli`,
  `cryptohostservice-module`, `korenet-umbrella-microsoftfabric-integration`
  running `korenet-api:pattern-hotfix-7.9.35` — see
  `RB-SA-IMAGE-RESTORE-WAVE-001`) is captured in component
  `Baseline.observedImage`. `ExpectedImage` stays unset — image equality is
  NOT asserted in v1. Assert it only after the image-restore runbooks land.
- Components degraded at capture time (`korenet-umbrella-banking` 0/10,
  `lickcli` 0/1, `fnb-qa-harness` 0/2, blockscout frontend 0/1, etc.) keep
  their real replica assertions — the comparator *should* flag them until
  remediated. `Baseline.knownDegraded` points at
  `docs/mqsga/global-banking-discovery-gap-assessment-2026-11-02.md`.
- Dormant helm-owned `umbrella-*` core (intentionally 0/0) asserts
  `MinReplicas=0/MaxReplicas=0` + `Baseline.scaledToZero`.
- Bank namespaces without the `korenet-edge` trio carry
  `Baseline.edgeDeployment: "absent"` on the agent-node plus a manifest-level
  `Baseline.edgeAbsentNamespaces` list — a rollout plan signal, not drift.

## Files

| File | Scope | Contents |
|---|---|---|
| `cluster-sa-southafricanorth.korenet.json` | Region | 237 components: 236 Deployments + 1 CronJob across `korenet` (232) and `korenet-umbrella` (5) namespaces; includes the `fnb-agent-node` desk |
| `cluster-sa-southafricanorth.banks.json` | Bank | 31 `bank-*` namespaces: 31 `*-agent-node` desks + `korenet-edge`/`korenet-edge-bank-server`/`korenet-edge-gateway` trio in 7 namespaces (52 components) |
| `cluster-australiasoutheast.banks.json` | Bank | 4 `bank-*` namespaces, `*-agent-node` desks only (4) |
| `cluster-canadacentral.banks.json` | Bank | 2 `bank-*` namespaces (`rbc`, `td-bank` @ `bank-tdomcatt`), agent-node desks only (2) |
| `cluster-eastasia.banks.json` | Bank | 3 `bank-*` namespaces, agent-node desks only (3) |
| `cluster-eastus.banks.json` | Bank | 16 `bank-*` namespaces, agent-node desks only (16) |
| `cluster-japanwest.banks.json` | Bank | 4 `bank-*` namespaces, agent-node desks only (4) |
| `cluster-sea-southeastasia.banks.json` | Bank | 7 `bank-*` namespaces, agent-node desks only (7) |
| `cluster-uaenorth.banks.json` | Bank | 6 `bank-*` namespaces, agent-node desks only (6) |
| `cluster-ukwest.banks.json` | Bank | 5 `bank-*` namespaces, agent-node desks only (5) |
| `cluster-westeurope.banks.json` | Bank | 13 `bank-*` namespaces, agent-node desks only (13) |
| `cluster-akskoreneet.korenet.json` | Region | 8 Deployments in `default` ns on akskoreneet |
| `global.core.json` | Global | Seed: `omega-engine` + omega10/20/30 header set on `akskoreneet` `default` ns (verified live) |

Totals: 13 manifests, 362 components; 92 `bank-agent-node` desk Deployments
in the DSM corpus + `fnb-agent-node` in `korenet` ns = 93 live bank desks per
`RB-RTN-GLOBAL-DESKS-001.yaml` (2026-11-26). Three observer
artifacts also live here (`omega-engine-dsm-observer-sea-southeastasia.yaml`,
`omega-engine-kubeconfig-sea-southeastasia.yaml`,
`omega-engine-livefeed-patch.yaml`) — operational inputs, not manifests.

## Adding a manifest

1. Capture live state (`kubectl get deploy -o json`) — never author desired
   state from memory of what "should" be running.
2. Emit one component per observed workload, sorted by `Namespace` then
   `Name`; `MinReplicas`/`MaxReplicas` from observed desired replicas,
   `Metadata: {}`, provenance in `Baseline`.
3. Set `Required` only for components whose absence must flip the verdict.
4. Keep `Version` an integer and bump it; `ManifestId` follows
   `dsm-<scope>-<scopekey>-vN`; keep `IssuedBy`/`IssuedAtUtc` honest.
5. Validate: `python -m json.tool <file>` — and remember every `Metadata`
   key is an assertion.
