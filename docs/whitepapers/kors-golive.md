# KORS.GoLive — Genesis Activation Pipeline

**Module:** `KORS.GoLive.Module/` (with `GenesisBlock07.Module/`, `Genesis.Reconcile.Service/`, `KoreNet.JPM.Genesis.Module/`)
**Publisher:** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Status:** Production

## 1. Abstract

KORS.GoLive is the 19-section autonomous activation pipeline that brings a
KoreNet environment (sovereign mesh, vault, rails, governance) from a
pre-deployed "cold" state to a fully armed, audited, and governance-active
"go-live" state. Its completion criterion is absolute: Sentinel, GBCC, and
KORS itself must all report ACTIVE with armed status, and
`GlobalAutonomyState` must equal `ACTIVE`. Anything less is a failed
Go-Live and must not ship.

## 2. Scope & Positioning

KORS.GoLive **is**:

- The environment activation pipeline.
- The arming authority for autonomous governance.
- The reconciliation authority for the genesis block and the first
  anchored epoch.

KORS.GoLive **is not**:

- A deployment tool. Deployment is Helm + Azure DevOps. KORS runs after
  deployment completes.
- An operational runtime. Once it reports ACTIVE, ongoing operations
  move to Sentinel + KoreOrchestrator + KorePulse.

## 3. Architecture

```
   operator ─▶ ┌────────────────────────────┐
               │    KORS.GoLive.Module      │
               │                            │
               │  GoLiveController          │
               │  GoLiveService             │
               │  Section runners (×19)     │
               │  ArmingAuthority            │
               └──────────┬─────────────────┘
                          │
         ┌────────────────┼────────────────┐
         ▼                ▼                ▼
     Sentinel          GBCC           KoreChain
       arm              arm            anchor
         │                │                │
         └────────┬───────┴────────────────┘
                  ▼
          GlobalAutonomyState = ACTIVE
```

## 4. Key Concepts

**Section.** One of 19 distinct, idempotent pipeline sections. Each
section has explicit preconditions, an execution body, and explicit
postconditions. A section that fails leaves its postconditions
falsified, which halts the pipeline.

**Genesis Block.** The first KoreChain block for the environment;
references the hashes of the configuration, policy, and identity
artefacts used to bootstrap.

**Arming.** The act of transitioning a governance module from
`ACTIVE_UNARMED` to `ACTIVE_ARMED`. Only the arming authority in
KORS.GoLive can perform it, and only after Sentinel has observed the
corresponding anchored evidence.

**GlobalAutonomyState.** The platform-wide state flag. Only `ACTIVE` is
a valid post-GoLive terminal state.

## 5. Public Interfaces

### 5.1 REST

- `POST /api/kors/golive/start`
- `GET /api/kors/golive/status`
- `POST /api/kors/golive/resume` — resume from a specific section.
- `POST /api/kors/golive/abort` — explicit abort; requires dual-control.

### 5.2 gRPC

- `StartGoLive`, `GetStatus`, `GetSectionReport`, `Resume`, `Abort`.

## 6. Security & Compliance

- Every section run is LICK-signed and anchored.
- Arming operations require dual-control signer certificates.
- The pipeline is fail-closed: any precondition or postcondition
  violation halts and requires explicit operator intervention.
- Abort produces a signed abort record and a full section-by-section
  report.

## 7. Data & Persistence

- Per-run section state in PostgreSQL.
- Genesis artefacts (config, policy, identity snapshots) stored immutably
  and referenced by hash from the first KoreChain block.

## 8. Operations

- **Deployment.** AKS workload; runs are typically invoked from a Helm
  post-install job or from LICKCLI.
- **Observability.** Per-section duration, failure-section distribution,
  time-to-ACTIVE.
- **Mandatory completion.** A Go-Live that does not end with Sentinel,
  GBCC, and KORS all ACTIVE-armed and `GlobalAutonomyState = ACTIVE` is
  not a Go-Live. Operators must not declare success otherwise.

## 9. Integration Points

- **Upstream.** AdminPortal, LICKCLI, Azure DevOps pipelines.
- **Downstream.** Every module the environment activates — primarily
  Sentinel, GBCC, KoreChain, KoreVault, KoreOrchestrator, KoreNet.API.

## 10. References

- `KORS.GoLive.Module/Controllers/`
- `KORS.GoLive.Module/Services/`
- `GenesisBlock07.Module/`
- `Genesis.Reconcile.Service/`
- `KoreNet.JPM.Genesis.Module/`
