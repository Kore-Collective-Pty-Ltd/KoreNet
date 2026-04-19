# QU.E.S.T. — Strategic Operations System (General Benjii)

**Module:** `Quest.Module/` (with `GeneralBenjii.CommandCenter.Module/`, `GeneralBenjii.Allocation.Module/`)
**Publisher:** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Status:** Production

## 1. Abstract

QU.E.S.T. is the strategic-operations system of KoreNet. Operated through
the General Benjii command center, QU.E.S.T. coordinates multi-module
campaigns that span liquidity, compliance, risk, and settlement — the kind
of operations that cannot be modelled as a single transfer but must be
planned, tracked, and attested across dozens of participating rails and
counterparties. QU.E.S.T. is where the commanders (General Benjii, Admiral
Togo, Captain Benton, King Kong, Hachiko) plan, issue, and verify
campaigns.

## 2. Scope & Positioning

QU.E.S.T. **is**:

- A campaign engine — plan, schedule, dispatch, attest.
- The General Benjii command center (operator surface).
- The allocation engine (rail, vault, signer allocation across a
  campaign).
- The integration point for Lloyd's-style insurance verification and
  Q.U.E.S.T. quantum-arbitrage deployments.

QU.E.S.T. **is not**:

- An execution engine. It dispatches to KoreOrchestrator, PayLockX,
  KoreSettlement, and KoreBridge for execution.
- A ledger. Effects are recorded in KoreVault and Fabric.Data.

## 3. Architecture

```
   operator ─▶ ┌──────────────────────────┐
               │       Quest.Module       │
               │                          │
               │  QuestService             │
               │  CampaignPlanner          │
               │  AllocationService        │
               │  AttestationService       │
               └──────────┬───────────────┘
                          │
   ┌──────────────────────┼──────────────────────────┐
   ▼                      ▼                          ▼
GeneralBenjii.       KoreOrchestrator.          PayLockX /
CommandCenter        Module                     KoreSettlement
```

The `quest-cli` tool (`backend/quest_cli.py` in the PayLockX suite)
provides an operator CLI for deploying QU.E.S.T. matrices, connecting to
KoreBank and KoreNow, and verifying insurance policies.

## 4. Key Concepts

**Campaign.** A named multi-step operation with an explicit goal, a
set of participants, an allocation plan, and a success criterion.

**Allocation.** The mapping of campaign steps to vaults, signers, and
rails. Validated against policy before the campaign can begin.

**Attestation.** The post-step, LICK-signed record that a step
completed under the declared policy. Attestations anchor on KoreChain.

**Persona Command.** Each campaign has a commanding persona (General
Benjii, Admiral Togo, Captain Benton, King Kong, or Hachiko). Personas
carry their own entitlement and their own audit trail.

**Insurance Verification.** QU.E.S.T. can attach insurance policy
verification (e.g., Lloyd's policy lookup) as a campaign precondition.

## 5. Public Interfaces

### 5.1 gRPC

- `PlanCampaign`, `StartCampaign`, `StepCampaign`, `CloseCampaign`,
  `GetAttestations`.

### 5.2 REST

- `POST /api/quest/campaigns`
- `GET /api/quest/campaigns/{id}`
- `POST /api/quest/campaigns/{id}/steps`
- `GET /api/quest/attestations/{id}`

### 5.3 CLI

`quest-cli deploy`, `quest-cli connect korebank`, `quest-cli connect
korenow --settlement quantum`, `quest-cli verify --lloyds_policy ...`,
`quest-cli status`.

## 6. Security & Compliance

- Commanding personas must present a KoreID passport of Military or
  Omniversal level.
- Every allocation is LICK-signed and policy-bound.
- Campaigns are fail-closed: any step that cannot be attested halts the
  campaign and escalates.

## 7. Data & Persistence

Campaign definitions and attestations in PostgreSQL; attestation hashes
anchored on KoreChain. Campaign plans archived in Blob storage.

## 8. Operations

- **Deployment.** AKS workload; command-center UI under
  `GeneralBenjii.CommandCenter.Module`.
- **Observability.** Per-campaign step latency, attestation lag,
  allocation failure rate.

## 9. Integration Points

- **Upstream.** AdminPortal, quest-cli, GeneralBenjii command center.
- **Downstream.** KoreOrchestrator, PayLockX, KoreSettlement,
  KoreBridge, KoreVault.

## 10. References

- `Quest.Module/Services/`
- `Quest.Module/Protos/`
- `GeneralBenjii.CommandCenter.Module/`
- `GeneralBenjii.Allocation.Module/`
