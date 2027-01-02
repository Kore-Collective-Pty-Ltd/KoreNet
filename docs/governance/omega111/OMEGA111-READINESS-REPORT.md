# OMEGA111 readiness report — entitlements, execution binding, GO LIVE

Observed: 31 December 2026 about 19:36–19:55 UTC, and 1 January 2027 about 02:10–02:25 UTC.
Source: `origin/main` at `a787f8e8af0d`; `main` has since advanced.
All live checks were read-only. No Entra, Azure, Kubernetes or financial state was changed.

Statuses: VERIFIED, IMPLEMENTED_NOT_DEPLOYED, BLOCKED, FAILED, NOT_VERIFIED.

This repository is public. Security findings are reported to the owner privately and are not
detailed here.

## Execution authorization defect

| Reported | Observed | Status |
|---|---|---|
| `KoreNet.Execute` scope absent | The scope is defined and enabled (admin consent only) on app `b145aae8-d696-45db-b2f3-edb06cf75c32`. The running gateway does not advertise it: `KORENET_EXECUTE_SCOPE_REGISTERED` is in the repository manifest but not live. | IMPLEMENTED_NOT_DEPLOYED |
| Execution `NOT_ENABLED` | Confirmed. No `KORENET_BOB_EXECUTE_*` value is live; the manifest keeps it `false` by design. | IMPLEMENTED_NOT_DEPLOYED |
| Operator entitlement `NOT_VERIFIED` | No delegated consent grant exists on the app. `KoreNet.Bob.Execute` is assigned to no principal. | NOT_VERIFIED |
| Dedicated execution binding unverified | No separate execution identity, certificate or grant policy is deployed. | NOT_VERIFIED |
| PNR preflight unverified | PNR reports armed, kill-switch clear. No execution preflight was exercised. | NOT_VERIFIED |

The chain in the directive is already implemented: `executorExecute.ts` in the gateway and
`gatewayExecutionAuth.ts` in Bob. What remains is provisioning and deployment.

## Gateway build and rollout

| Item | Status |
|---|---|
| `main` cannot serve MCP: registering the `entra.entitlement.*` tools throws in `createMcpServer`, which runs on every request. Do not publish a gateway image from `main` until PR #9964 is merged. | FAILED |
| `main` records no successful dispatch: the `agentsAsk` success path is missing, so agent delivery always reports unverified (#9415). Fixed in PR #9964. | IMPLEMENTED_NOT_DEPLOYED |
| `main` edge app uses `delegated_workiq` without importing it. Fixed in PR #9964. | IMPLEMENTED_NOT_DEPLOYED |
| USETTL admission test pins 80 members; the registry has 97 since `9e552f3c17b8`. The roster owner must confirm the 17 admissions before the pin changes. | BLOCKED |
| Required Secret `usettl-ksscp-member-registry` is absent from `korenet-copilot`, so applying the manifest would stall | BLOCKED |
| Eight manifest env vars are not live, and the live image differs from the manifest | IMPLEMENTED_NOT_DEPLOYED |

Live images: gateway `sha256:13570907…`, edge `sha256:9ed75a80…`, Bob `sha256:1c955fa9…`.
PRs #9977, #9978 and #9983 also change the gateway; reconcile them with #9964 before merging.

## CI on `main`

102 Python tests fail beyond the `tests/known-failures.txt` ratchet on this PR. The same tests
also fail on two unrelated PR runs (53070324849, 53068796350), so they come from `main`. Status: FAILED.

## Identity and role assignment matrix

| Capability | Contract | Status |
|---|---|---|
| KoreNet.Read | delegated scope | VERIFIED (definition) |
| KoreNet.Write | delegated scope | VERIFIED (definition) |
| KoreNet.Execute | delegated scope, admin consent | IMPLEMENTED_NOT_DEPLOYED |
| KoreNet.Payments.Initiate | app role `Payments.Execute`, enforced by the gateway but not defined in Entra | BLOCKED |
| Other 49 capabilities | proposed only, nothing provisioned | NOT_VERIFIED |

Registry: `config/entitlements/korenet-entitlement-registry.yaml`.
Reproduce: `python Scripts/verify_entitlement_readiness.py` (exit 2 while anything is BLOCKED).

`Scripts/verify_golive_gates_omega777.py` was not run end to end.

## GO LIVE gates

The 12 gates come from `config/convergence/GO-LIVE-DIRECTIVE-OMEGA-777.yaml`.

| Gate | Evidence | Status |
|---|---|---|
| G01 PNR and kill-switch | `golive_getGoLiveReadiness` READY, correlationId `d02c7414-cd2a-4755-883b-7a13538e71ec` | VERIFIED |
| G02 API health | `/health/ready` 200 | VERIFIED |
| G03 Deployment digest | Both digest-pinned; `korenet-api` 2/2 but `korenet-korenet-api` 1/1, directive requires 2/2 | FAILED |
| G04 Fleet liveness | Heartbeat read returned HTTP 401 on both fleet MCP servers | NOT_VERIFIED |
| G05 LIFE ladder | Not run | NOT_VERIFIED |
| G06 Heartbeat store | Consumer subscription active, 0 dead-letters; persisted heartbeats not readable (401) | NOT_VERIFIED |
| G07 Outbox drain | 1 of 787,419 rows not delivered to EventBus after 6 attempts (`UnauthorizedAccessException`); directive requires 0. Health still reports Healthy | FAILED |
| G08 Runbook receipts | 50 authorized-and-completed pairs in 48h executor logs; the other 10 of 60 logged FAILED | VERIFIED |
| G09 Settlement finality | 6 SETTLED transactions recorded for 31 December; KoreChain anchor not checked | NOT_VERIFIED |
| G10 Manifest health | Not run | NOT_VERIFIED |
| G11 Zero-trust identity | Not run | NOT_VERIFIED |
| G12 Evidence register | This report; no independent review yet | NOT_VERIFIED |

The 10 failed runs include five of `RB-KORENET-GO-LIVE-PROD-001`.
The gate script previously reported G08 as passed from a fixed December receipt; it now reads
executor logs. It also accepted 1/1 replicas for G03; it now requires 2/2.

The **41 acceptance checks were not found** in the repository or local session history.
They are NOT_VERIFIED, and no substitutes were written.

## Deliverables

| # | Deliverable | Status |
|---|---|---|
| 1 | Entitlement registry | IMPLEMENTED_NOT_DEPLOYED |
| 2 | Identity and role matrix | VERIFIED for existing contracts (above) |
| 3 | Entra provisioning manifests | Execute definitions already exist in Entra; others NOT_VERIFIED |
| 4 | Consent requirements | Steps 3–4 below |
| 5–6 | Plugin and MCP registry, installation manifests | NOT_VERIFIED. One gateway with module aliases exists; ChatGPT host registration needs the owner |
| 7–8 | Gateway policy, agent capability matrix | NOT_VERIFIED (not reassessed) |
| 9 | Execution binding configuration | BLOCKED on steps 3–4 below |
| 10 | Source and tests | IMPLEMENTED_NOT_DEPLOYED |
| 11–12 | Runbooks and approval requirements | Existing: `PLUGIN-BOUNDARY.md`, `docs/incident-9589/KSSCP-RECOVERY.md` |
| 13–15 | Evidence, GO LIVE report, blocker register | This document; independent acceptance NOT_VERIFIED |

## Blocker register — authorized actions, in order

1. **KSSCP publisher:** reconcile `members.json` into Secret `usettl-ksscp-member-registry` in
   `korenet-copilot` and check it with `Scripts/verify_ksscp_registry.py`
   (`docs/incident-9589/KSSCP-RECOVERY.md`).
2. **Release approver:** merge PR #9964, then roll out the gateway manifest and an image built
   from reviewed `main`. Execute is then advertised while execution stays disabled.
3. **Platform identity owner:** provision a separate execution workload identity, mTLS certificate
   and exact grant policy (`Tools/mcp-sovereign-gateway-server/PLUGIN-BOUNDARY.md`).
4. **Entra administrator:** assign `KoreNet.Bob.Execute` to that workload only, then consent
   `KoreNet.Execute` for the approved client only.
5. **Signing owner:** issue a signed approval for one non-financial runbook and verify its receipt.
6. **Owner:** decide on `korenet-korenet-api` replicas (G03) and act on the private security findings.

Not changed here: #9415 and #9589 (authenticated fleet delivery) and #8558 (SQL-only closure)
remain open. `PLUGIN-BOUNDARY.md` still says `KoreNet.Execute` is not registered in Entra; that is
out of date.
