# WORKLOAD_DOWN — Keep-Off Inventory & Decision (read-only)

| | |
|---|---|
| **Generated** | 2026-07-23 UTC |
| **Source** | Live read-only `kubectl get deploy` sweep of `default` + `korenet` on cluster `akskoreneet` |
| **Scope** | Deployments where `readyReplicas < spec.replicas` |
| **Authority** | Read-only inventory. No scale/bring-up action taken. Bring-up is an owner decision. |

> **Accuracy note:** classification below distinguishes only what the cluster
> *objectively reports* — `spec.replicas == 0` (intentionally scaled to zero =
> **OFF**) vs `spec.replicas >= 1` with unready pods (**genuine fault**). Whether an
> OFF service *should* be running is **not** determinable from cluster state alone and
> is left as an explicit owner decision. No service's intended state is inferred or
> fabricated.

---

## Summary

| Namespace | Not-ready | Scaled-to-zero (OFF, `0/0`) | Genuine fault (`desired >= 1`) |
|---|---|---|---|
| `default` | 73 / 551 | 71 | 2 |
| `korenet` | 9 / 515 | 9 | 0 |

**Key finding:** the overwhelming majority of "not-ready" workloads are **`0/0` —
intentionally scaled to zero**, i.e. deliberately OFF, not crashing. Only **2**
workloads are genuine faults (desired ≥ 1 but not ready).

---

## Genuine faults (act — desired ≥ 1, not ready)

| Namespace | Deployment | Ready | Nature | Handoff |
|---|---|---|---|---|
| `default` | `investec-pb` | `0/2` | Fail-closed on missing credentials (readiness `/readyz` → 503). **Not crashing.** | `RB-INVESTEC-PB-SECRET-PROVISION-001` (inert, gated) |
| `default` | `inward-confirmation-ingestor` | `1/2` | One replica unready — needs a per-pod diagnosis (describe + logs) before any action | TBD — read-only diagnosis first |

These are the only two workloads that warrant investigation as faults. Everything
else below is OFF by configuration.

---

## Keep-off decision framework (for the 80 OFF workloads)

For each OFF (`0/0`) deployment the owner picks exactly one:

- **KEEP OFF** — intended off (decommissioned, superseded, cost-parked, shadow-only,
  or never-launched). No action. Safe default.
- **BRING UP** — should be running; requires an owner-confirmed target replica count
  and a gated scale (never an agent-initiated scale of a payment/settlement workload).

> Default recommendation: **KEEP OFF** until an owner explicitly confirms a service
> must run. Bringing a payment/settlement-adjacent workload up is a state change and,
> for money-movement-adjacent services, is Tier-2 and not agent-liftable.

---

## OFF inventory — `default` (71, `0/0`)

Grouped for owner triage. Grouping is by name only; it does **not** assert intended state.

**Payments / settlement / rails (money-movement-adjacent — bring-up is Tier-2, gated):**
`payments`, `paymentreconciliation`, `payment-diagnostics`, `payblockx`, `korepayx`,
`settlement`, `settlement-authority`, `ledger-core`, `liquiditycard`, `korerouter`,
`koretradex`, `spot-commodity-exchange`, `revolut`, `paystack`, `stripehook`,
`skr-issuance`, `shadow-balancing`, `reconciliation-cron`

**Crypto / chain / vault:**
`bitcoinservice`, `korenet-smartcontract`, `smartcontracts`, `korenet-stablecoin`,
`stablecoin`, `korevaultdao`, `quantumhandshake`, `sustainable-gold`, `vale`

**Platform / API / identity:**
`admin`, `auth`, `controlcenter`, `korenet-fastapi`, `korenet-koreid`, `korenet-fx`,
`rememberme`, `ual`, `ucc`, `verify`, `verify-module-verify`, `validation`,
`korenet-validation`, `workflow-job`, `migration-runner`, `migration-runner-infra`

**Observability / monitoring / diagnostics:**
`monitoring`, `korenet-monitoring`, `prometheus`, `sentinel-live-monitor`,
`sentinel-omniview`, `korenet-sentinel-enforce`, `quest`, `sniffsniff`, `watchdog`,
`korenet-koredoctor`

**Data / integration / mesh / infra:**
`microsoftfabric-integration`, `nvidiaaifoundry-integration`, `signalr-integration`,
`mesh`, `koretunnel`, `koresshdelivery`, `physical-storage-network`,
`satellite-verification`, `morrison`, `nomfc-community`, `smartcity`

**Pulse / values / misc:**
`korepulse`, `korenet-korepulse`, `korevalues`, `korenet-korevalues`, `rrr`, `sahara`

## OFF inventory — `korenet` (9, `0/0`)

`agent-heartbeat`, `fabric-data`, `governance-dashboard-governance-dashboard`,
`korechain-api`, `korenet-akskoreneet-controlcenter-frontend`,
`korenet-infrastructure-fastapi`, `reconciliation-cron`, `superadmin-dashboard`,
`treasury-dashboard-build`

---

## Recommended next actions

1. **`investec-pb`** — route through `RB-INVESTEC-PB-SECRET-PROVISION-001` once an
   operator loads real Investec credentials into Key Vault. Until then, `0/2` is the
   correct fail-closed posture (not an outage to force-heal).
2. **`inward-confirmation-ingestor`** — read-only `describe` + `logs` on the unready
   pod to determine root cause before any action.
3. **80 OFF workloads** — owner walks the groups above and marks KEEP OFF / BRING UP.
   No agent-initiated bring-up of payment/settlement workloads; those are Tier-2 gated.
