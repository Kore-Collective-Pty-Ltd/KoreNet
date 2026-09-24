# CoreBankingAdapters Architecture

## Overview
CoreBankingAdapters is a component of the KORS ecosystem, following onion architecture principles.

## Layers
- **Core**: Domain entities, value objects, interfaces, domain services
- **Infrastructure**: Repository implementations, external service clients, messaging
- **Service**: ASP.NET Core hosting, background workers, health checks

## Dependencies
- KoreNet.Shared (HealthGate, common abstractions)
- LICK.KoreNet (signing/verification)
- KoreAudit (audit trail)
- KoreToggles (feature/policy toggles)

## Fail-Closed Policy
All services enforce fail-closed behavior:
- If Toggle service unreachable: service refuses to start
- If LICK verifier unreachable: service refuses to start
- If Audit append unreachable: service refuses to start
- If Schema registry unreachable: service refuses to start
