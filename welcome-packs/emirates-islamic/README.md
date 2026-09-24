# Emirates Islamic Bank KoreNet Welcome Pack

## Tenant

- Portal: `https://eib.korenet.cloud`
- Bank code: `EIB`
- Expected BIC: `MEBLAEAD` (bank confirmation required before production)
- State: `PENDING_BANK_INPUT`; no production rail, vault link, or payment is active
- Activation gate: `productionEnabled: false`
- Credential store: encrypted tenant-scoped intake on the existing KoreNet portal PVC; encryption key supplied from Key Vault

## Integration scope

The tenant provides credential intake, rail and pipeline readiness, statement ingestion,
reconciliation, settlement-confirmation visibility, exception routing, CIF/Flexcube account
validation, and maker-checker requests to link an existing sovereign vault. It does not
create balances, fund vaults, or submit payments by itself.

Planned rails: SWIFT, UAEFTS/RTGS, UAE IPP, H2H file exchange, Open Banking, and Flexcube/CIF.
Each rail remains fail closed until Emirates Islamic supplies and validates its contract.

## Emirates Islamic inputs

1. Confirm the contracting legal entity, BICs, branch identifiers, and service ownership.
2. Supply separate sandbox and production API, Flexcube/CIF, OAuth, webhook, and SFTP
   specifications, including idempotency, rate limits, and maintenance windows.
3. Supply OAuth/API, CIF/Flexcube, mTLS, webhook-signing, and SFTP credentials through
   `eib.korenet.cloud`; never email them or place them in tickets.
4. Supply settlement-account aliases, currencies, cutoffs, Islamic finance product/account
   mappings, statement formats, reject codes, and reconciliation identifiers.
5. Name operations, security, Sharia governance, fraud, treasury, certificate-rotation, and
   incident contacts.
6. Provide account-ownership and signing-authority evidence before any vault-link request.

## Network and whitelisting

Emirates Islamic must provide separate sandbox and production values for:

- Source public NAT CIDRs permitted to call KoreNet APIs and upload credentials.
- Bank API, OAuth, Flexcube/CIF, OCSP/CRL, webhook, SFTP, and DNS FQDNs with ports/SNI names.
- Bank-side allowlisting of KoreNet egress NAT CIDRs supplied during deployment.
- Webhook destination `eib.korenet.cloud`, allowed methods, retries, and signature scheme.
- SFTP host-key fingerprints and accepted algorithms; password-only SFTP is rejected.
- TLS 1.3 and mTLS certificate subjects, SANs, issuers, expiry, revocation endpoints, and
  rotation overlap. Self-signed certificates require explicit bank security approval.
- DNS CAA approval and bank-side proxy/WAF requirements.

Credential upload remains unavailable until source CIDRs are enforced at WAF/ingress and the
dedicated upload token is delivered through an independent channel.

## Credential allowlist

Only the `EIB-*` names declared in `config/banks/emirates-banks.yaml` are accepted, including
the dedicated CIF/Flexcube aliases. Unknown names and values above 24 KiB are rejected. Values
go directly to Key Vault; responses and logs contain secret names only. Rotate API secrets at
least every 90 days and certificates before the bank-defined renewal threshold.

## Vault link

A request requires an existing vault ID, masked account reference, currency, ownership
evidence, and two distinct approvers. It cannot fund a vault or mutate a ledger. Activation
requires KoreNet RBAC, maker-checker approval, reconciliation, and Emirates Islamic validation.

## Acceptance and cutover

- DNS, TLS, mTLS, WAF/CIDR, portal PVC, Key Vault key injection, and NetworkPolicy verified.
- Sandbox OAuth, mTLS, Flexcube/CIF, statement, duplicate, retry, timeout, and reject tests pass.
- Webhook replay protection and SFTP host-key pinning pass.
- Islamic product/account mappings and Sharia governance contacts are confirmed by the bank.
- Vault ownership, two-person approval, monitoring, error routing, rollback, and credential
  revocation evidence pass.
- Production activation requires a signed bank acceptance record and governed AKS rollout.

No account number, balance, vault ID, credential, or claim of an existing Emirates Islamic
relationship is embedded in this pack.

## PDF document set

- [Complete welcome-pack binder](pdf/emirates-islamic-complete-welcome-pack.pdf)
- [Welcome and executive overview](pdf/01-welcome-executive-overview.pdf)
- [Onboarding and whitelisting](pdf/02-onboarding-whitelisting.pdf)
- [Credential intake and rotation](pdf/03-credential-intake.pdf)
- [Technical integration specification](pdf/04-technical-integration.pdf)
- [Sovereign vault linking](pdf/05-sovereign-vault-linking.pdf)
- [Edge deployment and operations](pdf/06-edge-deployment-operations.pdf)
- [Security, compliance, and acceptance](pdf/07-security-compliance-acceptance.pdf)