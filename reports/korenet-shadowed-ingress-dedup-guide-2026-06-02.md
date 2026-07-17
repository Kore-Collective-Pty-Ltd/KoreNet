# KoreNet Shadowed Ingress Dedup Guide (Read-Only Planning)

Snapshot: 2026-06-02
Scope: 99 shadowed hosts (multi-ingress claims)

## Objective

For each shadowed host, select exactly one canonical ingress (winner) that routes to a backend with ready endpoints, and mark all others as drop candidates.

## Required evidence before marking a winner

1. Service endpoints are non-empty and include ready addresses.
2. Target deployment/statefulset has desired=ready.
3. Health endpoint on target backend returns healthy/ready.
4. Ingress class and annotations match active traffic path.
5. TLS secret exists and is valid for host.

## Decision statuses used in CSV

- `needs-live-endpoint-check`
- `high-risk-needs-live-endpoint-check`
- `blocked-missing-service`

## Suggested decision rule order

1. Prefer ingress whose backend has ready endpoints now.
2. If multiple are ready, prefer prod namespace policy owner.
3. If same backend behind aliases, keep the oldest intended canonical object and retire generated duplicates.
4. If no backend ready, mark blocked and defer dedup until service recovery.

## Artifacts

- `korenet-shadowed-ingress-dedup-matrix-2026-06-02.csv`
- `korenet-readonly-register-2026-06-02.md`
- `korenet-missing-dark-services-2026-06-02.csv`
