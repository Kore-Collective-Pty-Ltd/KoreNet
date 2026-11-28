# Payroll MCP remote activation handoff (#8707)

## Existing source-backed integration
The ChatGPT-facing entry is the Entra edge documented in
docs/omegafinal/CHATGPT-GATEWAY-2026-11-22.md. It fronts
Tools/mcp-sovereign-gateway-server and filters tools via
services/mcp-entra-edge/chatgpt-tool-policy.v1.yaml.
Do not route through the generic MCP proxy or bypass its closed tiers.

## Proposed engineering work, not active grants
- Bind the payroll MCP server to the internal authenticated gateway, with a
  dedicated workload identity and a tenant-bound HR/payroll role. Map only
  approved aggregate read tools after owner and security review; do not
  expose employee reference queries or draft payloads until DLP review.
- Confirm tenant claims, audience, issuer, delegated scope, redaction and
  cross-tenant isolation. Never reuse a global service key as caller identity.
- Obtain reviewed CRM/Fabric contracts for inactive/active duplicate lookup,
  secure employee upsert, draft-only staging and receipt lookup. Do not
  substitute the payroll run, card load or settlement endpoints.
- Require exact period, currency, gross-to-net authority, approved employee
  record, evidence references and idempotency key for future draft writes.
  Define conflict handling, read-back and audit receipt before enabling.
- Verify CARB and benefit policy/amounts, internal FastPass and Eternal Gateway
  enrollment evidence, and competent authority treaty eligibility separately.
- Benjii Prime/Sentinel integration: publish only aggregate health, correlation
  and error codes through approved operational routes. No names, government
  IDs, bank details, individual salary amounts or credentials in telemetry.
- Acceptance: authenticated MCP initialize/tools/list, authorized aggregate
  CRM read, denied unapproved write, cross-tenant isolation, signed deployment
  digest, audit correlation, MQSGA review and explicit connector connection.
  No changes to agent grants or Entra edge exposure made in this batch.

## Statutory sources
SARS Guide for Employers in Respect of Employees' Tax (2027):
https://www.sars.gov.za/guide-for-employers-in-respect-of-employees-tax-2027/
SARS UIF: https://www.sars.gov.za/types-of-tax/unemployment-insurance-fund/
SARS 2026 budget FAQ:
https://www.sars.gov.za/about/sars-tax-and-customs-system/budget/budget-2026-frequently-asked-questions/
The estimator supports accrual periods in 2026/2027 tax years only and
uses explicit contribution bases. It is not an EMP201 calculation, tax
directive, or proof that employee and employer contribution history matches.
