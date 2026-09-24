# Charles Schwab New York Requested Tenant - KoreNet Welcome Pack

## Evidence status

This pack records an owner-requested New York operating location for the repository profile `Charles Schwab Bank` (`CSCHUS6S`). The existing KoreNet pack identifies the head office as Westlake, USA; it does not establish a New York branch, branch BIC, bank agreement, or settlement authority.

## Proposed platform

- Tenant: `charles-schwab-new-york`
- Proposed portal: `charles-schwab-new-york.korenet.cloud`
- Non-settling sandbox: `sandbox.charles-schwab-new-york.korenet.cloud`
- Canonical evidence: `welcome-packs/us-banks/charles-schwab`
- Existing vault reference: `CSCHUS6S_CORRIDOR`
- Requested rails: Fedwire, ACH, CHIPS, SWIFT GPI and FedNow
- Trusted topology: declared, not active
- Ledger pipelines: observe-only; posting and finality disabled

## Activation boundary

No production host, New York branch identity, rail, vault ownership, ledger posting, funding, or settlement is activated by this pack. Activation requires verified New York branch evidence, branch BIC, bank approval, credentials, maker-checker authorization, and reconciled execution receipts.

## Required bank inputs

1. New York legal-entity or branch registration.
2. Authoritative branch BIC and regulated operating address.
3. Executed onboarding and data-processing agreements.
4. Production and sandbox API endpoints.
5. Workload Identity-compatible OAuth and mTLS credentials.
6. Named operations maker and checker.

Secrets belong in Azure Key Vault and must never be added to this pack.
