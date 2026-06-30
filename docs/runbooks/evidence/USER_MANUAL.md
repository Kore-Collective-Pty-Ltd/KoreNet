# User Manual — RB-MASTER-SOVEREIGN-FULL-STACK-V1

## 1. System overview
KoreNet is a sovereign settlement + connectivity platform (Layer 3 connectivity, Layer 4 S.A.T.O.S.H.I settlement). This runbook operates the platform in **shadow mode** — observational only, never armed.

## 2. How to read dashboards
- Every screen shows a persistent `shadowMode / armed=false` banner.
- The Master Control Plane Dashboard shows a health grid of all 27 control planes; green = healthy, amber = degraded, red = fail-closed.
- `correlationId` appears on every panel — use it to trace any value end-to-end.

## 3. How to interpret cards
- **Master Control Status** — overall posture + healthy/total planes.
- **Settlement Status** — pending, settled-today, exceptions, UETR.
- **Bank Routing** — corridor → selected rail + candidates.
- **Error** — severity + topic (`korenet-*-errors`) + code + correlationId.
- **Incident Alert** — HIGH/CRITICAL incidents and whether quorum escalation is required.

## 4. How to trace a transaction (UETR, hashes)
1. Copy the `correlationId` or `UETR` from any card.
2. Use the Settlement Dashboard UETR search → see all correlated rail messages.
3. For finality, open the Proof-of-Settlement artefact (hash linkage) — verify the hash chain and LICK signature reference.

## 5. How to monitor settlement
- Watch the Settlement Dashboard aging buckets and exception count.
- A rising exception count or a fail-closed plane is your signal to alert the operator.

## 6. How to use toggles
- In shadow mode toggles are **read-only**. You can see state but cannot enable live-fire.
- Enabling any live-fire toggle (`killSwitch`, `atomicSettlement`, `cardAuthorisation`, `tradingExecution`, …) is **out of scope** for this runbook and requires a separate GO-LIVE quorum. **Do not attempt to enable live-fire from this manual.**
