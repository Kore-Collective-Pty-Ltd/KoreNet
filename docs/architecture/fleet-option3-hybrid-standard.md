# Fleet Option 3 Hybrid Standard

This document records the active standardization mode for broad KoreNet fleet work.

## Selected choices

- **Tenant meaning:** multi-tenant platform and tenant provisioning
- **Service strategy:** hybrid shared core + service-specific adapters
- **Delivery target:** all fleet agents plus service apps

## Canonical artifacts

- `config/fleet/service-inventory.option3.yaml`
- `config/fleet/hybrid-shared-contract.option3.yaml`
- `config/fleet/service-adapter-profiles.option3.yaml`
- `AGENTS.md`
- `.github/copilot-instructions.md`

## Shared core

The shared core defines the cross-fleet minimum contract for:

- health endpoints (`/health`, `/health/ready`, `/health/live`)
- structured JSON logging
- correlation IDs
- Service Bus error routing
- rollout and rollback gates
- tenant context propagation
- runbook confirmation and PNR preflight
- central agent policy inheritance

## Adapter model

The hybrid strategy explicitly allows adapters for domains that differ in expected behavior.

Current adapter families:

- `auth-entrypoint`
- `zero-trust`
- `api-first`
- `requires-remediation`
- `fx-adapter`
- `tenant-provisioning`

Adapters are declared in `config/fleet/hybrid-shared-contract.option3.yaml` and should only be introduced when a documented service-specific difference exists.

Concrete per-profile verification and rollout rules are declared in `config/fleet/service-adapter-profiles.option3.yaml`.

## Rollout waves

1. `identity-admin-tenant`
2. `portals`
3. `payments-settlement`
4. `routing-bridges`
5. `crypto-chain`
6. `telemetry-analytics`

## Verification expectations

Each wave should be verified with:

- canonical service-to-host resolution
- root-behavior validation against inventory expectations
- health/readiness/live checks
- authenticated workflow probes where applicable
- Service Bus error-routing validation
- tenant propagation checks
- fleet heartbeat and topology continuity

## Notes

- Root behavior is not uniform across the fleet. `200`, `302`, `403`, `404`, and `503` can all be meaningful depending on the service.
- The inventory file is the source of truth for expected root and health behavior.
- Services flagged as `requires-remediation` should not be treated as rollout-complete until their failures are addressed.
