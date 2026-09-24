# Revolut Netherlands Requested Tenant - KoreNet Welcome Pack

## Evidence status

This pack records an owner-requested Netherlands operating location for the canonical repository profile `Revolut Ltd` (`REVOGB21`). The approved source currently identifies the institution as GB/FCA with timezone `Europe/London`; it does not establish a Netherlands branch, branch BIC, bank agreement, or settlement authority.

## Proposed platform

- Tenant: `revolut-netherlands`
- Proposed portal: `revolut-netherlands.korenet.cloud`
- Non-settling sandbox: `sandbox.revolut-netherlands.korenet.cloud`
- Canonical bank source: `config/banks/revolut.yaml`
- Existing vault reference: `config/vaults/wise-revolut-vault-pairing.yaml`
- Requested rails: SWIFT, SEPA, Open Banking and ACH
- Trusted topology: declared, not active
- Ledger pipelines: observe-only; posting and finality disabled

## Activation boundary

No production host, branch identity, rail, vault ownership, ledger posting, funding, or settlement is activated by this pack. Activation requires verified Netherlands branch evidence, branch BIC, bank approval, credentials, maker-checker authorization, and reconciled execution receipts.

## Required bank inputs

1. Netherlands legal-entity or branch registration.
2. Authoritative branch BIC and regulated operating address.
3. Executed onboarding and data-processing agreements.
4. Production and sandbox API endpoints.
5. Workload Identity-compatible OAuth and mTLS credentials.
6. Named operations maker and checker.

Secrets belong in Azure Key Vault and must never be added to this pack.
