# CAMPAIGN-NO-STUBS-COMPLETION-001 — offline execution plan

Owner directive: "no stubs or missing — implement in full". Load remaining
non-payment work for offline execution.

## Hard exclusions (never executed by this campaign)

- Money movement, payment dispatch, settlement, crossings, ledger posts, bank
  posts, vault state changes, bank instructions.
- Any Node Desk / USETTL state change.
- Any change to AI governance (AGENTS.md authority sections, agent manifests,
  tool grants, RBAC, gate logic, PNR preflight, kill switch).

Items that need a cluster change are prepared and then stopped for the
owner's runbook confirmation phrase (see "Gated" below). Never bypass the
runbook executor with direct `kubectl` writes.

## Baseline (already done on branch `campaign/no-stubs-completion-001`)

- KoreNet.API integration layer: real gRPC/HTTP or fail-closed (KoreRouter,
  KoreNation, compliance AML/sanctions via omega30 + `SanctionsWatchlistFeed`,
  blockchain confirmation via `GetTransactionStatusAsync`, KoreNow honest
  status, KIP pack fail-closed, real health probes, wallet/vault real path).
- KoreNation.Module: full gRPC surface, Redis-backed `RegistryStore`
  (fails closed without `ConnectionStrings:Redis` / `REDIS_CONNECTION_STRING`),
  Kestrel HTTP1 :8080 + HTTP2 gRPC :50051, `k8s.yaml` reconciled to that.
- omega30 sanctions: `WatchlistSource.UK = "uk"` (UK FCDO list).
- Architecture: `docs/architecture/payment-finality-nostro-ffc.md`.

Images already built and pushed to `korenetsacr` (not rolled out):

| Image | Digest |
|---|---|
| `omega30-sanctions-intelligence:77.7.7-ukfix` | `sha256:ce75a8adee467d240126d17a7f33f3e2e03332b88ba0d2b3fcc194d8d29acb8e` |
| `korenet/korenation-module:77.7.7-redis` | `sha256:32ea9e4d3ab8e76eb8fc9a9a593b96fb7728605ee1c12dad763277304a0cebef` |

## Work items (offline, build freely)

1. **KoreNation semantic review + tests.** Review `KoreNationGrpcService.cs`
   after the dictionary→`RegistryStore` transform (citizen/passport create,
   proposal create, vote cast, duplicate-vote rejection, KoreId lookup scan).
   Add xUnit tests using `MemoryDistributedCache` *only in tests*. Build 0 errors.
2. **KoreNet.API image.** Rebuild `KoreNet.API` (0 errors), then build/push the
   `korenet-api` image via `az acr build` from a slim staged context (the repo
   root context is ~GBs; stage only the project-reference closure). Record digest.
3. **Connector/adapter inventory.** Enumerate every connector/adapter
   (bank edge, rail, SWIFT/ISO 20022, H2H, EBICS, crypto, oracle) and classify
   REAL / FAIL-CLOSED / STUB. Replace any stub that returns fabricated success
   with a real implementation or an explicit fail-closed result. No fabricated
   IDs, balances, confirmations or `Success=true` without upstream evidence.
4. **Escrow / atomic settlement wiring (code only).** Wire
   `AtomicSettlement.Module` escrow into crossing *execution code paths* so
   that a crossing cannot reach SETTLED without escrow lock + release evidence.
   Code + tests only; do not execute any crossing.
5. **ULL + finality completeness (read/code).** Verify ULL write path and
   Ledger Finality Mesh components exist and are wired per
   `payment-finality-nostro-ffc.md`; implement missing pieces (Booking A/B
   separation, "Nostro funded · FFC pending" status, Sentinel case on missing
   Booking B, query-before-retry). Tests required.
6. **CoreLedger trace tooling (read-only).** Build a read-only tracer that,
   given one CoreLedger reference / UETR, collects DLT, TRN, RTN, Booking A,
   Booking B, PCF, Oracle, ULL and finality-decision evidence and reports the
   strongest supported status. Never infer a stage it cannot evidence.
7. **Repo stub sweep.** Continue the fleet-wide no-stubs sweep across remaining
   modules/services (`NotImplementedException`, `TODO`, hardcoded success,
   `Task.FromResult(true)` health checks, `Random`-based IDs/amounts).
8. **Reconciliation/provisioning execution plan (doc only).** Write the plan
   listing each step that needs owner confirmation; execute none of them.

Each item: build + tests green, one commit per item on this branch, PR to
`main` at the end. Follow `.agents/skills/pr-governance` and
`shadow-mode-governance`.

## Gated — prepare, then stop for owner confirmation

Rollout order: `omega30-sanctions-intelligence` → `universal-settlement`
(korenet, then default) → `korenation`.

- **korenation rollout is NOT image-only.** Live `default/korenation` Service
  maps `grpc 50051 → targetPort 8080`; the new image serves gRPC on 50051
  (HTTP1 only on 8080). The runbook must also patch the Service grpc
  targetPort to 50051 and add containerPort 50051, and confirm the deployment
  carries `ConnectionStrings__Redis` or `REDIS_CONNECTION_STRING` (else pods
  fail closed at startup). Prepare a runbook with rollback digest captured
  from Ready pods; request the owner's `CONFIRM RUNBOOK EXECUTION: <id>`.
- universal-settlement / omega30 rollouts: image-only, health-gated, via the
  governed runbook executor, rollback digest from Ready pods.
