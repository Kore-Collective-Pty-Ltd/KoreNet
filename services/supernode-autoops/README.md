# SuperNode Autonomous Operations Controller

OMEGA777 Part XIII / Workstream M. A scheduled reconciliation controller that
keeps running without any chat, IDE or agent session: a Kubernetes CronJob
(`k8s.yaml`, hourly at :17) runs one cycle and exits.

| Layer | Source |
|---|---|
| Desired state | `config/supernodes/supernode-registry.v1.yaml` (Workstream B), baked into the image |
| Certification | `config/supernodes/certification-matrix.v1.json` (Part XXI generator) |
| Observed state | GET-only probes of approved health interfaces |
| Durable work orders | OmegaPrime (`services/omegaprime`, Azure SQL), registered as `PROPOSED` missions |
| Events | `korenet-audit-events`, `korenet-teams-events`, `korenet-infrastructure-errors` |
| Bounded repair | Unchanged: `services/koreops-autorem` keeps the only restart grant |

## Cycle

1. **Gate.** Read the PNR go-live status. Kill switch armed → `HALTED`, nothing
   runs. Status unreadable → `OBSERVE_ONLY`: probes run, no work order is
   registered.
2. **Registry.** Load and check the registry (schema, `FAIL_CLOSED`, unique
   ids); invalid → exit 2 and an infrastructure-error event.
3. **Probes.** Only nodes with a declared `host` under `AUTOOPS_PROBE_SUFFIXES`
   (default `korenet.cloud`), never `EXTERNAL_OPERATOR` nodes. One GET of the
   path in the node's `HTTP_PROBE` evidence (default `/health`), no redirects,
   no credentials. Records status, latency and TLS certificate expiry.
4. **Findings.**
   - `LIVE_NODE_PROBE_FAILED`: registry says `LIVE_HTTP`, probe fails.
   - `PROBE_OK_REGISTRY_NOT_LIVE`: registry says not live, probe answers.
   - `TLS_CERT_EXPIRING`: under 21 days (HIGH) / 7 days (CRITICAL).
   - `CERTIFICATION_MATRIX_STALE` / `_MISSING`: matrix is missing, malformed or has drift in node metadata, certification counts, or identities.
   - `SUPERNODE_EVIDENCE_BACKLOG`: one engineering-evidence remediation proposal per uncertified internally operated node; records the missing dimensions, excludes external-bank authority and never self-certifies.
   - `ENGINEERING_BLOCKER_OPEN`: a registry blocker owned by Engineering; distinct requirements receive distinct work-order IDs.
5. **External dependencies.** Every other blocker is carried in the report as
   an `OPEN` dependency with its owner. The controller never opens work orders
   for, or changes the status of, bank or external-operator dependencies.
6. **Work orders.** One per (node, finding), with a deterministic id
   `AUTOOPS-<sha256[:16]>`, so reruns hit OmegaPrime's 409 and are not
   duplicated. If that mission is already terminal (completed, cancelled, rolled
   back), the recurrence is registered as `<id>-R<n>`. At most
   `AUTOOPS_MAX_WORKORDERS` (25) new proposals per cycle; open missions do not
   count against the cap. Financial
   categories are always `HIGH` risk. Each one needs a human approval in
   OmegaPrime before any work is queued.
7. **Recommendations.** Outstanding certification dimensions, live nodes
   without observability evidence, slow health interfaces, and live nodes with
   no probe host.
8. **Report.** The cycle report JSON goes to stdout. Each event also goes to
   stderr as one JSON line, and to Service Bus when it is configured. A failed
   publish or OmegaPrime call exits 1. It never fails silently.

## What it cannot do

It has no Role, no mounted service-account token and no secrets of its own.
It cannot restart, scale, patch or exec. It does not write the registry,
certify nodes, move money, write ledger or vault state, instruct a bank or arm
anything. Registry changes still go through PRs and
`Scripts/validate_supernode_registry.py`.

## Run locally

```bash
cd services/supernode-autoops
pip install -r requirements.txt pytest
python -m pytest -q tests
python -m supernode_autoops --dry-run              # probes run, nothing is written
python -m supernode_autoops --dry-run --no-probes  # no network at all
```

## Configuration

| Env | Default | Meaning |
|---|---|---|
| `PNR_STATUS_URL` / `PNR_STATUS_TOKEN` | unset | Kill-switch status (read-only) |
| `PNR_REQUIRED` | `true` | `false` only for local development |
| `OMEGAPRIME_URL` | unset | Work-order sink; unset → `HELD_NO_SINK` |
| `OMEGAPRIME_PROGRAM_ID` | `OMEGAPRIME` | Program the missions are registered under |
| `SERVICE_BUS_NAMESPACE_FQDN` | unset | Service Bus via Workload Identity |
| `AUTOOPS_REQUIRE_EVENTBUS` | `false` | Exit 1 when Service Bus is not configured |
| `AUTOOPS_PROBE_SUFFIXES` | `korenet.cloud` | Allowed probe host suffixes |
| `AUTOOPS_WORKORDERS_ENABLED` | `true` | `false` = observe only |
| `AUTOOPS_MAX_WORKORDERS` | `25` | Per-cycle cap |
| `AUTOOPS_CERT_WARN_DAYS` / `_CRITICAL_DAYS` | `21` / `7` | TLS thresholds |

## Deploy

`pipelines/deploy-supernode-autoops.yml` (manual, `korenet-production`
approval): tests, ACR build pinned by digest, `kubectl apply`, one optional
immediate cycle. It has not been run. Prerequisites the owner has to provide:

- Register the ADO pipeline.
- Federated credential for SA `korenet/supernode-autoops` with Service Bus Data Sender,
  then set `SERVICE_BUS_NAMESPACE_FQDN` in `k8s.yaml`.
- Confirm the `OMEGAPRIME` program exists in OmegaPrime
  (`POST /api/v1/programs`).

## Estate-wide remediation

See `docs/operations/SUPERNODE-REMEDIATION-WAVE-2026-11-24.md` for the current 33-node evidence baseline, remediation ownership and acceptance gates. The controller emits one scoped and idempotent engineering evidence backlog per eligible internal node when the certification matrix matches the registry. External-operator nodes stay operator-dependent; bank-authoritative onboarding/settlement dimensions remain external. `--dry-run --no-probes` can preview the backlog without performing external writes. A green health endpoint never implies production certification or authorized bank/AI federation.


## MQSGA audit gating

AutoOps work orders now carry 16 MQSGA gates and state `NOT_EVIDENCED`;
they never claim an audit verdict. The controller rejects certification
matrices containing a forged `ControlsVerified` status, audit ID or seal
verification claim. Operators must use the authenticated MQSGA audit service
(`KoreNet.OmegaEngine/Mqsga`), with a separate auditor and seal verification,
pre- and post-deployment, before claiming production acceptance. A CI green
result or proposed work order is not an audit.
