# Enforcement Layer

This directory is the enforcement boundary for KoreNet production rollout.

## Required enforcement surfaces
- preflight policy in orchestrator
- admission policy in cluster
- CI policy on deployment asset changes

## Minimum deny conditions
- placeholder image references
- mutable image tags such as latest
- missing secret mappings
- heavy workloads on xs clusters without explicit override
- graph-enabled services without Graph identifiers
- eventbus-enabled services without Service Bus namespace and secret reference
- replicas above cluster class caps

## Expected implementation
- `preflight/` for local and CI validation scripts
- `gatekeeper/` or equivalent for admission control
- `schemas/` for deployable values contracts
