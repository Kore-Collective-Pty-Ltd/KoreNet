OmniView KRPT + Sentinel Playbook Pack
Generated: 2025-11-30T11:56:48.342574Z

This pack contains ready-to-use KRPT payload templates for Sentinel to drive OmniView.

FILES:

1) krpt-daily-standard.json
   - Profile: STANDARD
   - Range: last 24 hours
   - Mode: ALL accounts
   - dry_run = true, enforce_visibility = false
   - Use as: daily diagnostic / audit without corrections.

2) krpt-daily-standard-enforced.json
   - Profile: STANDARD
   - Range: last 24 hours
   - Mode: ALL accounts
   - dry_run = false, enforce_visibility = true
   - Use as: daily soft-enforcement run, where OmniView is allowed to correct visibility.

3) krpt-exception-filtered-template.json
   - Profile: STANDARD
   - Mode: FILTERED
   - Accounts: contains placeholder entries (KOREID, IBAN, ACCOUNT, VAULT, WALLET)
   - Use as: starting point for case-by-case exception sweeps.

4) krpt-godmode-emergency-current-month.json
   - Profile: GOD_MODE
   - Range: from start of current month to now (relative mode)
   - Mode: ALL accounts
   - High risk; requires SentinelSupervisor and explicit 'CONFIRM GOD MODE' phrase.
   - Use as: emergency response when you must guarantee visibility across the current month.

5) krpt-godmode-retro-audit-year.json
   - Profile: GOD_MODE
   - Range: last 365 days
   - Mode: ALL accounts
   - Focus: forensic audit, anchors + UV events, but per-txn KRPT disabled to reduce noise.

6) krpt-bank-specific-template.json
   - Profile: STANDARD
   - Range: absolute dates (fill per use case)
   - Mode: ALL
   - options.bank_filter = [ "FNB", "ABSA", "INVESTEC" ] by default (edit as needed).
   - Use as: targeted sweeps per bank / institution.

7) krpt-vault-only.json
   - Profile: STANDARD
   - Range: last 7 days
   - Scope: KoreVault + KoreChain only.
   - Use as: vault and chain-mirror health / visibility check.

USAGE WITH SENTINEL:

- Sentinel backend should read these JSON templates as 'playbooks' and:
  - fill any dynamic fields (e.g. absolute dates, specific accounts),
  - add correlation ids / operator info,
  - then publish to the Service Bus topic `krpt.triggers` in the `korenet` namespace.

- In the Sentinel UI, these can be exposed as one-click actions:
  - 'Daily Standard Audit (24h, dry-run)'
  - 'Daily Standard Enforcement'
  - 'Exception Sweep for Selected Accounts'
  - 'Emergency GOD_MODE (Current Month)'
  - 'Retro GOD_MODE Audit (Past Year)'
  - 'Bank-Specific Sweep'
  - 'Vault-Only Sweep'

Governance:

- Standard playbooks: allowed for SentinelOperator.
- GOD_MODE playbooks: restricted to SentinelSupervisor and require explicit typed confirmation plus environment checks.

This pack is intended to live under something like:
  docs/omniview/krpt-playbooks/
or a dedicated Sentinel configuration folder, and/or a small admin UI to manage them.