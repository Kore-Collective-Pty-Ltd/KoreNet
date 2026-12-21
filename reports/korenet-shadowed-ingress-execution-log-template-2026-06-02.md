# KoreNet Shadowed Ingress Execution Log Template

Use this log while executing ingress dedup changes.

## Session header

- Date (UTC):
- Change window:
- Operator lead:
- Observer / approver:
- Wave:
- Slot range:

## Preflight checklist

- [ ] Monitoring dashboards open (5xx, TLS, ingress errors)
- [ ] Rollback sheet open
- [ ] Target hosts validated for ready endpoints
- [ ] TLS secrets verified
- [ ] Service owner confirmations captured

## Per-host execution record

| UTC Time | Wave | Slot | Host | Winner Ingress | Drop Ingress | Precheck Pass | Change Applied | Postcheck Pass | Rollback Needed | Notes |
|---|---:|---:|---|---|---|---|---|---|---|---|
|  |  |  |  |  |  |  |  |  |  |  |

## Rollback events (if any)

| UTC Time | Rollback Wave | Rollback Slot | Host | Trigger | Action | Outcome | Notes |
|---|---:|---:|---|---|---|---|---|
|  |  |  |  |  |  |  |  |

## Wave closeout

- Wave status: (complete / partial / halted)
- Hosts completed:
- Hosts deferred:
- Incidents opened:
- Sign-off by:
- Next wave readiness:
