# koreops-autorem

KoreOps auto-remediation worker — the runtime side of the armed
`authorisedAuthorities.ops.autoRemediate` grant in
`config/fleet/orchestration-agents.option3.yaml`.

## What it does

Consumes operational events from Service Bus (infrastructure errors, ops
events, bank/sentinel/GBCC escalations, payment/settlement errors for
triage), classifies each event, and executes a bounded remediation set —
`restart-deployment` / `restart-pod` — when every gate passes. Every
decision is audited to `korenet-audit-events` and reports to benjii-prime.

## What it does not do

- Never touches financial surfaces. Events classified financial are
  audited + escalated only. The boundary is in `classify.py`, not config.
- Never purges or rewrites foreign dead-letter traffic — queue conditions
  are proposed, not executed.
- Executes nothing while the owner kill-switch is armed, or while the PNR
  status is unreadable (fail-closed).
- Deploys nothing, scales nothing, touches no secrets.

## Gates (all must pass)

1. `AUTOREM_ARMED=true` (operator soft brake)
2. PNR kill-switch clear (owner kill-switch is supreme)
3. classification != financial (hardcoded)
4. action in armed set
5. namespace allowlist + target denylist (`pnr|settlement|ledger|vault|…`
   names are denied even in allowed namespaces → proposal)
6. per-target cooldown (15 min default)
7. global hourly cap (20 default)

## Deploy

```bash
./provision_subscriptions.sh            # idempotent bus wiring
kubectl apply -f k8s.yaml               # SA + RBAC + Deployment
```
