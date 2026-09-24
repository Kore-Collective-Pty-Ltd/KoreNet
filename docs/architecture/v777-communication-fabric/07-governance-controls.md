# 07 — Governance Controls

V777 governance is the enforcement of the mesh MACHINE LAW across every communication
path and agent surface. Controls are declarative (in the spec), verified (by
`verify-fabric.ps1`), and gated (by the runbook-executor).

## Control catalogue

| ID | Control | Enforced by | Failure mode |
|---|---|---|---|
| G-01 | Fail-closed on ungoverned/unreachable path | Common.Fabric + spec `failClosed` | Reject + dead-letter |
| G-02 | State-change gate (confirmation phrase + PNR preflight) | runbook-executor | Refuse + `korenet-infrastructure-errors` |
| G-03 | No inline secrets | Key Vault + CSI + CI secret scan | Build fail |
| G-04 | Never Global Admin / no blanket admin | RBAC review + verify script | CI fail |
| G-05 | Every message correlation-aware | Common.Fabric envelope | Reject unsigned/uncorrelated |
| G-06 | Error routing to mapped topic | messaging layer | No silent suppression |
| G-07 | No communication silos (≥2 transports) | `verify-fabric.ps1` | CI fail |
| G-08 | No orphan references on rename | `verify-fabric.ps1` naming check | CI fail |
| G-09 | KoreID compulsory on virtualized data | Data Fabric governance | Quarantine + `korenet-compliance-errors` |
| G-10 | Human approval for Tier-2 | authority tiers + runbook-executor | Refuse without approval |

## State-change gate (unchanged, restated)

```mermaid
sequenceDiagram
  participant Op as Operator/Agent
  participant RB as runbook-executor
  participant PNR as PNR module
  Op->>RB: propose runbook (id, params)
  RB->>PNR: preflight GET /api/v1/pnr/go-live/status
  alt state != Armed OR killSwitchArmed OR unreachable
    RB-->>Op: REFUSE
    RB->>RB: publish RUNBOOK_EXECUTION_REJECTED -> korenet-infrastructure-errors
  else Armed && !killSwitch
    RB->>Op: require "CONFIRM RUNBOOK EXECUTION: <id>"
    Op->>RB: exact phrase
    RB->>RB: execute + audit + Teams notify
  end
```

## Naming governance (no orphans)

On any rename, the cascade updates registries, references, memories, vectors, APIs,
dashboards, and catalogues. `verify-fabric.ps1` cross-checks every entity key in the spec
against the fleet registry, mcp registry, and channel/topic map, and fails if any
reference is dangling.

## Compliance control planes

GBCC, KORS, PNR, Sentinel, Watchdog remain the compliance authorities. V777 does not add
a new gate; it wires each communication path so violations are detected and routed.

## Audit + evidence

Every gated action and every governance decision is KoreChain-anchored (GENESIS-07 root)
and evidence is retained by The Scribe. Teams interactions are auditable via the
channel↔topic mapping (bridge writes both legs).
