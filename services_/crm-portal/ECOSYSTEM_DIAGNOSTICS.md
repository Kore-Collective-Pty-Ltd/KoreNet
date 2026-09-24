# Card and CRM Dependency Diagnostics

The authenticated `GET /api/ecosystem/health` endpoint retains its existing
metadata-only default. Probing requires `probe=true` and does not send business
commands, forward the caller's credentials or follow redirects.

Example for the card and CRM applications:

```text
/api/ecosystem/health?probe=true&targets=cards-portal,crm-portal&limit=2&timeout=1.5
```

`targets` accepts unique registered keys, never URLs. `limit` is 1 through 16;
`timeout` is a finite value from 0.1 through 3 seconds per network operation.
The default remains eight targets and 1.5 seconds. A socket timeout is not a
guaranteed whole-request deadline. Responses are limited to 64 KiB per target.
Unknown, repeated or invalid query parameters return HTTP 400 before probing.

Each probe preserves `reachable`, `status` and `latencyMs`, and adds:

- `healthy: true`: recognized healthy/ready/ok JSON status or plain-text health.
- `healthy: false`: explicit unhealthy/degraded status or non-auth HTTP failure.
- `healthy: null`: health unverified, including authentication required, redirects,
  HTML pages, malformed payloads, oversized responses and transport failures.
- `reason`: machine-readable classification, without raw upstream error details.
- `verificationScope`: configured health endpoint only, never bank connectivity,
  issuer admission, settlement completion or financial readiness.

Aggregates separate reachable, healthy, unhealthy and unverified targets.
`selected`, `checked` and `notChecked` make partial coverage explicit. Protected
services are not described as disabled. Environment overrides remain supported;
`CARDS_PORTAL_URL` defaults to the inventory's `https://cards.korenet.cloud`.
The configured endpoint must be verified in the deployment environment.

Run the regression suite with:

```powershell
python -m pytest tests/test_crm_ecosystem_wiring.py --noconftest -q
```

## Release Scope

These changes improve CRM-owned discovery of card and CRM dependencies. They do
not complete every card product, deploy any service, establish tenant-wide
M365/Teams/Fabric integration or implement outbound fan-out delivery. Existing
fan-out records remain process-local notification plans, not delivery receipts.

Version numbers follow each product's own release line; there is no finite
"maximum internal version". The inspected CRM runtime metadata is `77.7.41` and
the separate React cards app declares `0.0.0`. Neither was changed to imply a
validated release. Image digests, source revisions, tests and live verification
must accompany each actual release. The card-manager repair and its executor
publication remain separate work from this diagnostic contract.