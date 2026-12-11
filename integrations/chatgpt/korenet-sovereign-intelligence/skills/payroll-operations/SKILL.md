---
name: payroll-operations
description: Use for KoreNet payroll gross previews, back-pay planning, statutory draft reconciliation and entitlement evidence checks.
---

# KoreNet payroll operations

Use the existing Entra-authenticated KoreNet Sovereign Intelligence connection.
Discover available tools before use; source code does not prove live availability.

- Use payroll.gross_preview for unpersisted gross arrears planning.
- Use payroll.reconcile_statutory_draft only for authorized, minimized inputs
  containing opaque HR-issued references and independently calculated amounts.
  It is not a tax calculation engine. Prefer synthetic fixtures when uncertain.
- Use payroll.evidence_checklist for opaque references to employment, bank
  ownership, tax, benefits, CARB, FastPass, Eternal Gateway, treaty eligibility,
  funding and approval. Supplied references are not verified evidence.
- payroll.roster_summary and payroll.policy_summary return real HR aggregates
  and require CRM credentials in the gateway; if unavailable, report the
  restriction; never bypass it using generic MCP invocation or another
  endpoint.
- Later standalone payroll tools are not automatically available in the gateway.
- Never enter identity documents, employee bank details or OAuth secrets in
  chat or plugin files. Authenticate through the host's Connect flow with
  Microsoft Entra ID. No shared bearer or static access token.
- Do not claim registration, allocation, preloading, remittance or settlement
  without authenticated authoritative receipts. This skill does not execute them.
