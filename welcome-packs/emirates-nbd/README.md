# Emirates NBD KoreNet Welcome Pack

## Tenant

- Portal: `https://nbd.korenet.cloud`
- Bank code: `ENBD`
- Expected BIC: `EBILAEAD` (bank confirmation required before production)
- State: `PENDING_BANK_INPUT`; no production rail, vault link, or payment is active
- Activation gate: `productionEnabled: false`
- Credential store: encrypted tenant-scoped intake on the existing KoreNet portal PVC; encryption key supplied from Key Vault

## Integration scope

The tenant provides credential intake, rail and pipeline readiness, statement ingestion,
reconciliation, settlement-confirmation visibility, exception routing, and maker-checker
requests to link an existing sovereign vault. It does not create balances, fund vaults,
or submit payments by itself.

Planned rails: SWIFT, UAEFTS/RTGS, UAE IPP, H2H file exchange, and Open Banking. Each rail
remains fail closed until Emirates NBD supplies and validates its production contract.

## Emirates NBD inputs

1. Confirm the contracting legal entity, BICs, branch identifiers, and service ownership.
2. Supply separate sandbox and production API specifications, base URLs, OAuth token URLs,
   scopes, webhook schemas, idempotency rules, rate limits, and maintenance windows.
3. Supply OAuth client credentials, API keys, mTLS client certificate/key, issuing CA chain,
   webhook signature key, and SFTP credentials through `nbd.korenet.cloud`; never email them.
4. Supply settlement-account aliases, supported currencies, cutoff calendars, value-date
   rules, return/reject codes, statement formats, and reconciliation identifiers.
5. Name operations, security, fraud, treasury, certificate-rotation, and incident contacts.
6. Provide account-ownership and signing-authority evidence before any vault-link request.

## Network and whitelisting

Emirates NBD must provide separate sandbox and production values for:

- Source public NAT CIDRs that may call KoreNet APIs and upload credentials.
- Bank API, OAuth, OCSP/CRL, webhook, SFTP, and DNS FQDNs with ports and TLS SNI names.
- Bank-side allowlisting of KoreNet egress NAT CIDRs supplied during deployment.
- Webhook destination `nbd.korenet.cloud`, expected methods, retry policy, and signing scheme.
- SFTP host-key fingerprints and allowed key algorithms; password-only SFTP is rejected.
- TLS 1.3 and mTLS certificate subjects, SANs, issuers, expiry, revocation endpoints, and
  rotation overlap. Self-signed certificates require explicit bank security approval.
- DNS CAA approval for `korenet.cloud` certificates and bank-side proxy/WAF requirements.

Inbound credential upload remains unavailable until the supplied source CIDRs are enforced
at WAF/ingress and the dedicated upload token is delivered through an independent channel.

## Credential allowlist

Only the `ENBD-*` names declared in `config/banks/emirates-banks.yaml` are accepted. The UI
rejects unknown names and values above 24 KiB. Values are written directly to Key Vault;
responses and logs contain secret names only. Rotate OAuth/API secrets at least every 90 days
and certificates before the bank-defined renewal threshold.

## Vault link

A link request requires an existing vault ID, masked bank-account reference, currency,
ownership evidence reference, and two distinct approvers. The request cannot fund the vault
or mutate a ledger. Activation follows KoreNet RBAC, maker-checker approval, reconciliation,
and bank confirmation.

## Acceptance and cutover

- DNS, TLS, mTLS, WAF/CIDR, portal PVC, Key Vault key injection, and NetworkPolicy verified.
- Sandbox OAuth and mTLS handshake pass; no production credential appears in sandbox.
- Statement, duplicate, retry, timeout, rejection, return, and reconciliation tests pass.
- Webhook signature/replay tests and SFTP host-key pinning pass.
- Vault-link ownership and two-person approval evidence pass.
- Monitoring, EventBus error routing, escalation contacts, rollback, and credential revocation
  are demonstrated.
- Production activation requires a signed bank acceptance record and the governed AKS rollout.

No account number, balance, vault ID, credential, or claim of an existing Emirates NBD
relationship is embedded in this pack.

## PDF document set

- [Complete welcome-pack binder](pdf/emirates-nbd-complete-welcome-pack.pdf)
- [Welcome and executive overview](pdf/01-welcome-executive-overview.pdf)
- [Onboarding and whitelisting](pdf/02-onboarding-whitelisting.pdf)
- [Credential intake and rotation](pdf/03-credential-intake.pdf)
- [Technical integration specification](pdf/04-technical-integration.pdf)
- [Sovereign vault linking](pdf/05-sovereign-vault-linking.pdf)
- [Edge deployment and operations](pdf/06-edge-deployment-operations.pdf)
- [Security, compliance, and acceptance](pdf/07-security-compliance-acceptance.pdf)