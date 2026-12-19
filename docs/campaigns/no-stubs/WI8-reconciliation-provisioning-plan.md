# WI8 — Reconciliation / provisioning execution plan (DOCUMENT ONLY)

Nothing below has been executed. Each step lists its prerequisites and the owner
confirmation it needs. State-changing steps go through the governed runbook
executor and stop for `CONFIRM RUNBOOK EXECUTION: <id>` (AGENTS.md, Confirmation Gate Protocol + PNR preflight).
No step moves money, posts to a ledger/bank, or changes vault/Node Desk/USETTL state.

| # | Step | Kind | Prerequisites | Owner confirmation |
|---|---|---|---|---|
| 1 | Rotate `AZURE_SERVICE_PRINCIPAL` client secret (current one rejected: `AADSTS7000215`) | Credential | Key Vault access | Owner rotates; no agent action |
| 2 | `az acr build` korenet-api from slim context (`Scripts/stage_acr_context.py`, WI2) and record digest | Build/push (no cluster write) | Step 1 | Instructed in this campaign; record digest in PR |
| 3 | Resolve KoreNation target digest: runbook uses `sha256:32ea9e4d…cebef`; confirm against ACR manifest before use | Verification (read-only) | Step 1 | Owner confirms digest |
| 4 | Apply RBAC proposal `deploy/k8s/mcp-runbook-executor/rbac-korenation-rollout.yaml` | **AI-governance change (RBAC scope)** | PR review | Owner approval required; agents must not apply |
| 5 | Rollout `omega30-sanctions-intelligence` (image-only, health-gated, rollback digest from Ready pods) | Cluster write | Steps 1–2; runbook registered | `CONFIRM RUNBOOK EXECUTION: <id>` |
| 6 | Rollout `universal-settlement` — `korenet` namespace, then `default` | Cluster write | Step 5 healthy | `CONFIRM RUNBOOK EXECUTION: <id>` per namespace |
| 7 | Register + execute `RB-KORENATION-ROLLOUT-001` (Service grpc targetPort 8080→50051, containerPort 50051, `ConnectionStrings__Redis` ← `korenet-secrets` secretKeyRef; rollback to `sha256:31aa5d51…db831` + original ports) | Cluster write | Steps 3, 4, 6; status CANDIDATE→registered | Owner registration + `CONFIRM RUNBOOK EXECUTION: RB-KORENATION-ROLLOUT-001` |
| 8 | Provision Service Bus topics `sentinel-finality-cases`, `ull-finality-outcomes` + consumer subscriptions (WI5) | Infra provisioning | Namespace RBAC | Owner confirmation (new topics/consumers) |
| 9 | Shared escrow evidence store for WI4 crossing invariant (current store is process-local; multi-replica unsafe) | Infra provisioning | Storage choice (Redis/SQL) | Owner design decision |
| 10 | Configure AtomicSettlement escrow endpoint (WI4 fails closed until configured) | Config | Step 9; AtomicSettlement live | Owner — enables crossing path to *reach* SETTLED; still gated per crossing |
| 11 | Configure `PaymentConfirmationFabric:BaseUrl`, `CoreLedgerTrace:EvidenceDirectory`/`EvidenceUrlTemplate` for the read-only tracer (WI6) | Config (read-only paths) | Evidence export format `coreledger-trace-evidence.v1` | Not gated (read-only); owner informed |
| 12 | Build live read adapters CoreLedger/TRN/RTN/KoreChain/Oracle/ULL feeding `NostroFfcEvidenceBundle` | Engineering | Upstream read APIs + credentials | Not gated (read-only); design review |
| 13 | Read-only reconciliation run: nostro mirror vs Booking A/B evidence via tracer; output Sentinel candidates as a report | Read-only | Steps 11–12 | Not gated; findings to owner |
| 14 | Any correction arising from step 13 (re-post, retry, return) | **Money/ledger** | Query-before-retry guard result; Sentinel case | Once-only owner authorisation per item; never agent-executed |
| 15 | Wire real integrations for `LedgerSyncOrchestrator` steps (now fail closed `NOT_WIRED`, WI7) | Engineering | Ledger sync APIs | Design review |
| 16 | Review remaining WI3 leads (`LedgerAssertion/*`, `TreasuryCryptoPurchase/*`, `Swift*/GlobalRail*Orchestrator`, `LickService`, `VaultBankWithdrawalService`) and `KorePaymentMirror` health | Engineering | — | Not gated |
| 17 | Fix 37–41 pre-existing Common.Fabric test failures (LedgerLayers BEL/DLT/SLT/Orchestrator, FinalityVectorProjection, LickHmac) | Engineering | — | Not gated |

Order: 1 → 2 → 3 → 4 → 5 → 6 → 7; 8–13 independent of rollouts; 14 only after 13 and per-item owner authorisation.
