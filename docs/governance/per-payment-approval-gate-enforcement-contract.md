# Per-Payment Approval Gate — Enforcement Contract (executor wiring)

> **Status:** SPEC for human implementation. Reconstructed from the (unmergeable,
> contaminated) branch `feat/per-payment-approval-gate` and re-scoped against current
> `main`. The central approval engine (`KoreNet.Platform/Approvals/ApprovalEngine.cs`,
> `KoreNet.API/Services/ApprovalWorkflowService.cs`, `KoreNet.API/Controllers/ApprovalsV1Controller.cs`)
> is **already on `main`, fully implemented, no stubs**. This document specifies only the
> **force-settle executor enforcement** that binds a live-money action to an approved queue
> entry.
>
> **Governance framing (non-negotiable):** this gate makes the *live-money ACTION*
> require a re-verified human approval. It does **not** gate deployment or go-live. It adds
> a constraint; it grants **no** new capability. `SovereignBypassesStateChangeGate` stays
> `false`. All enforcement is **fail-closed**. Implementation and merge require **human
> review** (Tier-2 money path) — no agent may self-merge.

## 1. Envelope model (net-new, additive, safe to add as-is)

`KoreIdBankSettlement.Module/Models/ForcedSettlementApprovalEnvelope.cs` — a `sealed record`
that is a **claim only** (carries no authority):

| Field | Type | Rule |
|---|---|---|
| `ApprovalRequestId` | `string` (required) | Id of the approvals-queue request (`ApprovalRequest.RequestId`). |
| `KoreId` | `string` (required) | Must match the persisted settlement transaction. |
| `Uetr` | `string?` | When present, must match the persisted transaction. |
| `Amount` | `decimal` (required) | Must equal the persisted transaction amount. |
| `Currency` | `string` (required) | ISO currency; must equal the persisted transaction currency. |
| `BeneficiaryAccount` | `string` (required) | Must equal the persisted transaction beneficiary. |
| `Nonce` | `string` (required) | Single-use; a consumed nonce fails closed (replay protection). |
| `CorrelationId` | `string` (required) | Threaded through approval → force-settle → audit. |

## 2. Config

`KoreIdBankSettlement.Module/Config/ModuleConfig.cs`:
- `ApprovalsBaseUrl : Uri` (required HTTPS) — central approvals service base. Default to the
  core KoreNet.API URL; operator-overridable via `KoreIdSettlement:ApprovalsApiBaseUrl`.
- Keep the hard invariant `SovereignBypassesStateChangeGate => false`.

## 3. Enforcement algorithm — the force-settle executor MUST run this BEFORE moving funds

The executor (the code path that performs `force-bank-resettle-resync` money movement) must,
after the existing `SovereignAuthorizationService` identity check and BEFORE any downstream
settlement call:

1. **Envelope present + well-formed.** All required fields non-empty. Missing/blank → **BLOCK**
   (HTTP 400, `reason=approval-envelope-missing-or-invalid`). Fail closed.
2. **Load the approval server-side** from the central store via `ApprovalsBaseUrl`
   (`GET /api/v1/approvals/{ApprovalRequestId}` or the `IApprovalWorkflowService` equivalent).
   Not found / store unreachable → **BLOCK** (409 / 502; never assume approved). Fail closed.
3. **Status gate.** The approval MUST be exactly `Approved` (not Pending/Rejected/Expired/
   Escalated). Otherwise → **BLOCK** (409, `reason=approval-not-approved:<status>`).
4. **Exact match against the PERSISTED transaction (not the envelope alone).** Load the
   persisted settlement transaction by `KoreId` and verify **all** of:
   - `approval.Amount == persistedTxn.Amount == envelope.Amount`
   - `approval.Currency == persistedTxn.Currency == envelope.Currency` (ordinal, case-normalised ISO)
   - `approval.BeneficiaryAccount == persistedTxn.BeneficiaryAccount == envelope.BeneficiaryAccount` (ordinal)
   - `envelope.KoreId == persistedTxn.KoreId`
   - if `envelope.Uetr` present: `== persistedTxn.Uetr`
   Any mismatch → **BLOCK** (409, `reason=approval-payment-mismatch:<field>`). This defeats a
   tampered envelope claiming a different (larger / re-beneficiaried) payment than was approved.
5. **Single-use nonce.** Atomically consume `envelope.Nonce` against a durable
   consumed-nonce store (DB unique constraint or `ForcedSettlementAttemptStore`). If already
   consumed → **BLOCK** (409, `reason=approval-nonce-replayed`). Consume **before** the money
   move, in the same transaction/idempotency scope, so a crash cannot leave a reusable nonce.
6. **Only if steps 1–5 all PASS** → proceed to the existing, separately-gated settlement
   downstream call. (This gate is *additional to*, not a replacement for, the existing
   authorization + PNR/kill-switch posture.)
7. **Sovereign override does NOT bypass.** Even with `SovereignOverride=true`, steps 1–6 are
   mandatory (`SovereignBypassesStateChangeGate == false`).

## 4. BFF proxy surface (console — holds NO authority)

`KoreIdBankSettlement.Module/Program.cs` exposes three **proxy-only** endpoints (all
`RequireAuthorization()`), forwarding to the central approvals service — they surface the
queue + approve button so the *action* is gated, and hold no authority themselves:

| Console endpoint | Proxies to (`ApprovalsBaseUrl`) |
|---|---|
| `GET  /api/settlement/approvals/queue` | `GET  /api/v1/approvals/queue` |
| `POST /api/settlement/approvals/request` | `POST /api/v1/approvals/for-payment` |
| `POST /api/settlement/approvals/{requestId}/approve` | `POST /api/v1/approvals/{id}/approve` |

Frontend: `apps/koreid-bank-settlement-control/frontend/src/components/ApprovalsQueue.tsx`
(operator queue + approve UI; net-new, additive).

## 5. Audit + error routing (mandatory)

- Emit a `correlationId`-threaded audit event at every decision point (PASS and each BLOCK,
  with `reason`) to the audit trail / EventBus.
- Route enforcement failures to `korenet-payment-errors` / `korenet-settlement-errors` with
  `severity` and `correlationId`.

## 6. Required fail-closed tests

Add `KoreNet.Platform.Tests` / module tests proving each path **blocks and moves no funds**:
- missing/blank envelope; approval not found; status ≠ `Approved`; amount mismatch; currency
  mismatch; beneficiary mismatch; KoreId/UETR mismatch; **replayed nonce**; approvals store
  unreachable; `SovereignOverride=true` still enforced.

## 7. Implementation notes

- Build against **current `main`'s** live `KoreIdBankSettlement.Module` (module is deployed) —
  do **not** cherry-pick the stale branch files (325 commits behind; CRLF/BOM-contaminated).
- Add the envelope model + `ApprovalsBaseUrl` config + the 3 BFF proxies as additive changes;
  wire the step 1–7 enforcement into the existing force-settle executor path.
- Ship as a focused PR; **human review required before merge** (Tier-2 money path); confirmation
  phrase + PNR preflight remain in force for the live action.
