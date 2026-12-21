# OmegaFinalDataEstateInventory — 2026-10-02

Repo-discovered datastore inventory for the amendment A2/A3 phases. Scope:
this repository's actual evidence, not the whole Azure estate (which remains
a governed discovery step). Secret references are names only — never values.

## Discovered records (ProductionDataDependencyGraph edges)

| Service | Database | Schema/Store | Domain | Access | Platform | Authority | Secret ref |
|---------|----------|--------------|--------|--------|----------|-----------|------------|
| payment-confirmation-fabric | korenetprog.postgres.database.azure.com | settlement.payment (canonical_payment), settlement.bank_ack, settlement.inward_confirmations, settlement.inward_statements, settlement.inward_statement_entries, settlement.payment_status_view, settlement.posting_visibility, settlement.settlement_confirmation, settlement.agent_observations, settlement.payment_reason_records | PAYMENT_LIFECYCLE / SETTLEMENT_STATE | READ | POSTGRESQL | AUTHORITATIVE | KORENET_PG_CONNECTION_STRING / POSTGRES_CONNECTION_STRING |
| payment-confirmation-fabric | korenetprog | finality.payment_finality, payment_visibility_state | DELIVERY_FINALITY / VISIBILITY | READ | POSTGRESQL | AUTHORITATIVE | same |
| fnb-agent-node | korenetprog | bank_shadow_ledger (shadow_ledger.py) | SHADOW_LEDGER | READ_WRITE | POSTGRESQL | SHADOW — not bank truth | sync_worker DSN |
| ksscp-sidecar | korenetprog | ksscp registry (registryStore: postgres, umbrella values) | KSSCP_REGISTRY | READ_WRITE | POSTGRESQL | AUTHORITATIVE (config store) | Helm/k8s secret ref |
| EF Core modules (~40+, e.g. BankOnboarding, Block07, Escrow, FX, Fabric.Data, CardTokenVault, KoreCard…) | korenetprog | per-module DbContext | module domains | READ_WRITE | POSTGRESQL (Npgsql) | per-module | per-module |
| KoreNet.AzureSql | Azure SQL (target) | KoreNetSqlDbContext | SQL target surface | READ_WRITE | SQL | SQL_TARGET_CANDIDATE | per-module |
| pcf (in-process) | — | EvidenceVault (hash-chained), FlightRecorder (JSONL), inbox/outbox (SQLite), case register, transaction twin | EVIDENCE / AUDIT / CASE_STATE / TRANSACTION_TWIN | READ_WRITE | IN_PROCESS / FILE | LOCAL until durable deploy | n/a |
| Service Bus | — | topics (krpt, pcf, ops, ksscp-events) | EVENT_HISTORY | READ_WRITE | SERVICEBUS | AUTHORITATIVE (event transport) | serviceBus.namespaceFqdn |

## Services with psycopg2 discovered (access UNKNOWN, classify pending)

bank-dashboard, business-suite-api, external_integrations, fnb-agent-node,
koreacademy, ncd-portal, overdraft-dashboard, payment-confirmation-fabric,
swift-gpi-oracle.

## Honest gaps in this inventory

- Azure-side enumeration (actual databases, sizing, HA, backup) not performed —
  governed Azure discovery step.
- Per-module domain mapping for the ~40 EF Core modules is table-level work;
  the registry covers the domains the amendment names.
- `bank_shadow_ledger` is explicitly **not** authoritative — it can corroborate
  but never prove bank truth (existing convergence rule).
