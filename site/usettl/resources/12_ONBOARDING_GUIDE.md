# the Member Bank — Onboarding Guide

**Step 1 — Sign the pairing manifest.** Review `04_PAIRING_MANIFEST.json`
(<pairingId>). Bank authorized officer signs under board mandate; Kore
Collective countersigns.

**Step 2 — Admission.** Operator runs `nodedesk.usettl_admit` with
`CONFIRM USETTL ADMISSION: <bankNodeId>`. Registry records
`members/<bankNodeId>.json`.

**Step 3 — Desk verification.** `agent-<bankNodeId>` runs at
`http://<bankNodeId>-agent-node.korenet.svc.cluster.local:8080` — check
`/health`, event forwarding, Service Bus subscription.

**Step 4 — Channel enrolment.** Provide H2H/SWIFT/EBICS credentials +
mTLS cert. Desk goes live only after bank-side acceptance (fail-closed).

**Step 5 — First crossing.** Test crossing, small amount, `internal` rail;
verify MATCHED → SETTLED + certificate.

**Step 6 — Operations handover.** Receive ops manual, runbooks, playbooks;
join the Teams ops channel.
