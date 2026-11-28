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
