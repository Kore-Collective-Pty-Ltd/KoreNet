# KoreID Bank Settlement Control

Internal KoreNet treasury tool to forcibly **resettle, resync, PACS.028-nudge, capture bank
acknowledgement, and reconcile** a KoreID against its linked bank account — **only in
response to an authorised bank request**.

> **Production only. No mocks, no stubs.** Every downstream call hits a real approved
> production service. If any required endpoint, credential, or schema is missing the module
> **fails closed** with a configuration error and refuses to execute. Nothing is fabricated —
> the actual downstream status (SUCCESS / FAILED / PARTIAL / PENDING / REJECTED / UNSUPPORTED /
> NOT_FOUND) is surfaced for every step.

## Layout

| Path | What |
|---|---|
| `KoreIdBankSettlement.Module/` (repo root) | .NET 10 C# KoreNet module — the secure backend API. Registered in `KoreNet.Solution.sln`. |
| `apps/koreid-bank-settlement-control/frontend/` | React + TypeScript + Vite + Tailwind + MSAL React + React Query SPA. |

## Access

Only `Bryan@korenet.cloud` may use this tool. Enforced **server-side** (JWT
`preferred_username` / `upn` claim) and mirrored client-side. Any other identity is denied,
logged, and signed out.

## Secrets — injected from `koreconfigsa`

The module never inlines secrets. In-cluster, Azure Key Vault `koreconfigsa` is projected via
the Secrets Store CSI driver (Workload Identity) into `KoreIdSettlement__*` env, per
`KoreIdBankSettlement.Module/k8s.yaml`. The vault secrets consumed are:

```
koreid-settlement-account-resolution-url    -> KoreIdSettlement__AccountResolutionApiBaseUrl
koreid-settlement-orchestration-url         -> KoreIdSettlement__SettlementOrchestrationApiBaseUrl
koreid-settlement-resync-url                -> KoreIdSettlement__ResyncApiBaseUrl
koreid-settlement-pacs028-url               -> KoreIdSettlement__Pacs028ApiBaseUrl
koreid-settlement-bank-ack-url              -> KoreIdSettlement__BankAckApiBaseUrl
koreid-settlement-bank-confirmation-url     -> KoreIdSettlement__BankConfirmationApiBaseUrl
koreid-settlement-audit-url                 -> KoreIdSettlement__AuditApiBaseUrl
koreid-settlement-idempotency-url           -> KoreIdSettlement__IdempotencyApiBaseUrl
koreid-settlement-downstream-auth-secret    -> KoreIdSettlement__ApiAuthSecret
korenet-jwt-secret / korenet-jwt-public-key -> Entra JWT validation
```

The Payment Confirmation Reconciler URL is non-secret config pointing at the already-deployed
`payment-confirmation-reconciler` service.

## Payment Confirmation Reconciler population

After a resettle/resync the module populates the real PCR in two steps:

1. **(Gated, default OFF)** insert the dispatched-but-unconfirmed pending row into the PCR
   pending source using an **operator-supplied** parameterized `PcrPendingInsertSql` — the
   `settlement_transactions` schema is never guessed. Enable with
   `KoreIdSettlement__AllowPendingRowInsert=true` + `PcrPendingInsertSql` +
   `PcrPendingSourceConnectionString`; otherwise it fails closed.
2. POST the UETR to the deployed reconciler's `POST /reconcile/historical` and surface its
   honest CONFIRMED / PENDING / NOT_FOUND / UNCONFIRMED result.

## Omega777 sovereign override

The Omega777 master quantum-sovereign superadmin override is an **audited identity/authority
posture only**. It may re-execute a prior idempotency key and unlock elevated re-pull, and is
always written to the audit trail — but `SovereignBypassesStateChangeGate` is hard-wired
`false`: it never bypasses a downstream gate and never fabricates a result.

## Endpoints

```
POST /api/settlement/force-bank-resettle-resync   force resettle + resync + PACS.028 + ack + reconcile
POST /api/settlement/retrieve-bank-confirmation   retrieve a real bank-issued confirmation / slip
GET  /health /health/ready /health/live           liveness/readiness
```

## Build / run

```powershell
# backend module
dotnet build KoreIdBankSettlement.Module/KoreIdBankSettlement.Module.csproj -c Release

# frontend SPA
cd apps/koreid-bank-settlement-control/frontend
copy .env.example .env      # fill VITE_* (no secrets)
npm install
npm run dev
```
