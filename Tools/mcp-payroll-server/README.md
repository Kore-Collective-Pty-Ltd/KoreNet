# KoreNet Payroll MCP — phase 1 (#8707)

Private, local stdio MCP for read-only payroll visibility and unpersisted gross previews.
Uses the existing CRM export route and authentication contract documented in
Scripts/crm_payroll_export.py, with a bounded roster and duplicate/total checks.
Uses the config/benefit summary routes covered by PayrollReadinessServiceTests.cs.
No raw employee records, names, account numbers, tax IDs or credentials are returned.

## Run
Node 20+, install dependencies using the repository-approved package process,
run `npm test`, then `npm start` with CRM_API_KEY injected by an approved
secret mechanism. No network listener or production credential is bundled.
The service key is not an end-user authorization mechanism. Do not expose this
stdio process as a remote service until a reviewed identity-aware gateway
enforces tenant and role authorization and authenticates each caller.

## Explicit limitations
CRM salary_usd is NET per services/crm-portal/payroll_sovereign_policy.py.
Never map a gross preview into salary_usd. Gross-to-net, statutory periods,
PAYE/UIF/SDL, CARB, benefits and treaty eligibility require authoritative rules
and records. The connector reports unverified states instead of inventing them.
No draft employee upsert, entitlement enrollment, recurring schedule or
preload is implemented: no verified approved non-disbursing write contract
has been established. No bank dispatch or settlement tooling.

## Phase 2 acceptance
Confirm existing CRM/Fabric draft-only APIs, tenant-bound Entra scopes, PNR and
approval receipts; implement idempotent draft upsert and payroll staging,
statutory engine with effective-dated rules, CARB/benefit/identity/treaty
evidence adapters, Sentinel and MQSGA evidence. Add synthetic integration
tests, immutable deployment digest, gateway authentication and authenticated
read-only discovery. Require independent review before enabling any writes.
Do not create or widen agent grants in this PR. No production deployment claimed.

## Phase 2 — statutory draft reconciliation

`payroll_reconcile_statutory_draft` reconciles externally calculated ZAR gross, PAYE, employee/employer UIF, SDL and benefits per employee and month, checks a complete duplicate-free matrix, and returns aggregate net pay and employer cost plus a deterministic draft digest. It does not validate tax rates or calculation provenance. `payroll_evidence_checklist` inventories opaque reference IDs for employment, bank ownership, tax, benefits, CARB, FastPass, Eternal Gateway, treaty eligibility, funding and approval. All supplied references remain unverified, and no data is persisted or dispatched. Use synthetic fixtures for tests; real payroll inputs require authorized HR handling. No live binding or remote connector deployment is claimed.

## Phase 3 — employee onboarding reconciliation

`payroll_onboarding_snapshot` compares HR-issued employee references with the complete active CRM roster and aggregates CRM-reported gateway registrations. Absent references do not prove an employee is new; check inactive records before creating one. Only explicit registered/active/enrolled status counts as reported registration, and no CRM status proves an external treaty right. `payroll_plan_intake` generates a deterministic gross-pay intent digest with explicit pay periods and no persistence. This digest is not a payroll preload, HR approval or execution receipt. CARB policy, per-employee benefit records, tax authority, tenant-scoped remote authentication and the approved non-disbursing write endpoint must be verified before activation. Never pass names, IDs issued by governments, or account details to these tools.

## Phase 4 — statutory estimate and integration handoff

`payroll_statutory_estimate` provides a preliminary South African UIF/SDL funding estimate using explicit monthly bases, eligibility and contribution history, and separates prior tax-year back pay from current-year amounts. It assumes matching employee/employer UIF contribution history, requires that assumption to be verified, and cannot produce EMP201, a PAYE amount, net pay or an approved preload. See REMOTE-INTEGRATION.md for sources, gateway architecture and remaining approval-bound contracts. No live write or remote access grant is introduced.
