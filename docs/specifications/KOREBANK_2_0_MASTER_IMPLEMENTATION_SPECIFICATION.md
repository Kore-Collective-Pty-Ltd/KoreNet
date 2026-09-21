# KoreBank 2.0 Unified Banking Ecosystem

Version: 2.0.0

Status: Implementation Handoff

Date: 2026-09-10

Document ID: KOREBANK-2.0-MASTER

## 1. Purpose and Authority

This is the master implementation specification for the consolidated KoreBank and
KoreNet ecosystem upgrade. It combines the owner's capability scope and detailed
handoff payload into a single delivery contract. It is a specification, not evidence
that the features are implemented, tested, enabled in production, or deployed.

The normalized source payloads in section 2 preserve supplied keys, values, array
order, and spelling. Only the pasted standalone line numbers and presentation
whitespace have been removed. `enabled: true` and the deployment booleans express
target requirements, not current runtime configuration or execution authorization.
Section 2.1 is the latest functional handoff and takes precedence where it conflicts
with the earlier ecosystem payload. Compatible earlier requirements remain recorded;
their presence does not imply implementation or activation.
Sections 3-12 define proposed implementation contracts and acceptance criteria;
unresolved business decisions are explicitly listed in section 11.

This document does not modify agent authority, RBAC grants, runbook gates, PNR
preflight, or the owner's kill switch. Existing governance in
[AGENTS.md](../../AGENTS.md) remains authoritative. Ordinary human banking
workflows use authenticated, delegated authority and maker-checker controls;
AI-triggered financial execution remains separately governed. Neither UI access
nor this handoff authorizes funds movement.

### Selected Escrow Provider: VellumPay

The owner identified **VellumPay**, website `https://vellum.ie`, as the requested
integration provider. This selection is recorded in the CRM escrow catalogue as
`NOT_CONNECTED`, not as a deployed service or verified escrow custodian.

Official sources checked on 2026-09-10:

- [VellumPay product page](https://vellum.ie/vellumpay): describes payment options,
  open banking, installments, reconciliation and settlement integration.
- [Partner page and regulatory disclosure](https://vellum.ie/partners): states
  that Vellum is a technology/referral partner, does not hold client funds, and
  relies on licensed institutions for settlement and funds movement.
- [Contact page](https://vellum.ie/contact): provides a vendor enquiry path.

The inspected public pages did not supply an escrow provisioning API specification,
custodian mandate, sandbox contract, or evidence of SARB/other central-bank nodes.
Their existence or availability cannot be determined from these pages. The website
is not an API base URL. Marketing descriptions do not establish custody, technical
access, or authorization for the KoreNet tenant.

Before implementing a provider adapter, obtain the vendor partner integration pack:
versioned API specification, sandbox and production endpoints, authentication and
credential reference names, webhook signature/replay rules, idempotency guarantees,
licensed custodian/jurisdiction, provisioning and lock/release-finality semantics,
and any applicable central-bank node authorization evidence. Never place secrets
in a form or specification. No VellumPay provisioning endpoint or central-bank
connection is invented by this implementation, and no data is automatically sent
to the public website. Existing escrow case intake remains separate.

## 2. Normalized Owner Handoff (Earlier Ecosystem Payload)

```json
{
  "project": {
    "name": "KoreBank 2.0 Unified Banking Ecosystem",
    "version": "2.0.0",
    "status": "Implementation Handoff",
    "identityProvider": "KoreID",
    "authentication": { "sso": true, "mfa": true, "passkeys": true, "deviceTrust": true }
  },
  "branding": {
    "preserveExistingColors": true,
    "preserveLogo": true,
    "replaceExistingPortalLayout": true,
    "mobileFirst": true,
    "responsive": true
  },
  "navigation": {
    "header": ["Dashboard", "Accounts", "Payments", "ETransfer", "Cards", "Payroll", "Vault", "Support", "Profile"],
    "sidebarEnabled": true,
    "roleBasedVisibility": true
  },
  "roles": {
    "Employee": ["Dashboard", "Accounts", "Payments", "ETransfer", "Cards", "Payroll", "Vault", "Support", "Profile"],
    "Manager": ["Team", "Approvals", "Budgets"],
    "BusinessUser": ["CorporateAccounts", "MerchantBanking", "Invoices", "BusinessReporting"],
    "Treasury": ["Treasury", "Liquidity", "Settlement", "FX", "Funding", "EscrowManagement", "NostroManagement", "VostroManagement"],
    "Compliance": ["AML", "KYC", "Audit", "Monitoring"],
    "Administrator": ["Users", "Roles", "Security", "Integrations", "System"]
  },
  "modules": {
    "Accounts": {
      "enabled": true,
      "features": ["Checking", "Savings", "JointAccounts", "Statements", "Analytics", "Beneficiaries", "LinkedAccounts"]
    },
    "Payments": {
      "enabled": true,
      "features": ["SendMoney", "RequestMoney", "InternalTransfers", "WireTransfers", "WiseTransfers", "ApplePay", "GooglePay", "QRCodePayments"]
    },
    "ETransfer": {
      "enabled": true,
      "features": ["EmailTransfer", "SMSTransfer", "KoreIDTransfer", "AutoDeposit", "RequestMoney", "TransferHistory"]
    },
    "Cards": {
      "enabled": true,
      "features": ["DebitCards", "CreditCards", "VirtualCards", "FreezeCard", "PINManagement", "SpendingControls"]
    },
    "Payroll": {
      "enabled": true,
      "features": ["Payslips", "DirectDeposit", "Benefits", "TaxDocuments", "PayrollHistory"]
    },
    "Vault": {
      "enabled": true,
      "features": ["EmergencyFund", "VacationFund", "RetirementFund", "EducationFund", "HomeSavings", "AutoSave", "RoundUpSavings"]
    }
  },
  "universalTransferForms": {
    "enabled": true,
    "scope": "Entire KoreNet Ecosystem",
    "channels": ["KoreBank", "KoreOne", "Payroll", "Treasury", "Merchant", "Corporate", "CRM", "NCD"],
    "supportedTransferTypes": ["InternalTransfer", "ETransfer", "PayrollTransfer", "CorporateTransfer", "TreasuryTransfer", "MerchantSettlement", "WireTransfer", "WiseTransfer", "WalletTransfer"],
    "requiredFields": ["SourceAccount", "Destination", "TransferType", "Amount", "Currency", "Reference", "ApprovalRouting"]
  },
  "settlementEngine": {
    "enabled": true,
    "settlementSources": ["CustomerAccount", "SettlementAccount", "TreasuryAccount", "EscrowAccount", "InsuranceVault", "ReserveVault", "TreasuryVault", "NostroAccount", "VostroAccount"],
    "processingFlow": ["Submitted", "Validated", "Approved", "SettlementRequested", "BankAcknowledged", "Delivered", "Reconciled", "Completed"]
  },
  "escrowSystem": {
    "enabled": true,
    "features": ["EscrowHold", "EscrowRelease", "EscrowSettlement", "EscrowAudit", "EscrowReconciliation"]
  },
  "insuranceVault": {
    "enabled": true,
    "selfSettlement": true,
    "coverageTypes": ["SettlementFailure", "DeliveryFailure", "PayrollProtection", "MerchantProtection", "CorporateProtection"],
    "rulesEngine": true,
    "reimbursementTracking": true,
    "auditRequired": true
  },
  "nostro": {
    "enabled": true,
    "features": ["CrossBorderSettlement", "LiquidityManagement", "CorrespondentBanking", "MultiCurrencySettlement", "ForeignExchangeSettlement"]
  },
  "vostro": {
    "enabled": true,
    "features": ["InboundSettlement", "PartnerBankSettlement", "InterbankOperations", "Reconciliation", "AuditTracking"]
  },
  "forceSettlementIntegration": {
    "enabled": true,
    "integrateExistingPortal": true,
    "features": ["ForceResettle", "ForceResync", "Reconcile", "PACS028Tracking", "BankAcknowledgementTracking", "DeliveryFailureDetection", "SettlementRecovery"]
  },
  "deliveryMonitoring": {
    "enabled": true,
    "dashboardWidgets": ["PendingSettlements", "FailedSettlements", "FailedDeliveries", "EscrowHolds", "VaultCoverage", "SettlementExceptions", "NostroLiquidity", "VostroReconciliation"]
  },
  "trackingTimeline": {
    "enabled": true,
    "stages": ["Authenticated", "Validated", "Approved", "Submitted", "SettlementRequested", "BankAcknowledged", "Delivered", "Reconciled", "Completed", "AuditRecorded"]
  },
  "operationsRecovery": {
    "enabled": true,
    "actions": ["Resubmit", "Resync", "ForceReconcile", "ForceSettlement", "EscrowRelease", "InsuranceSettlement", "VaultSettlement", "NostroRebalance", "VostroReconcile"]
  },
  "security": {
    "framework": "Q.U.E.S.T",
    "controls": ["RBAC", "ZeroTrust", "MFA", "Passkeys", "ConditionalAccess", "DeviceTrust", "FraudMonitoring", "ImmutableAuditTrail"]
  },
  "audit": {
    "enabled": true,
    "track": ["Transfers", "Settlements", "EscrowActions", "VaultActions", "NostroMovements", "VostroMovements", "Approvals", "Reconciliations"]
  },
  "eventBus": {
    "enabled": true,
    "events": [
      "transfer.created", "transfer.submitted", "transfer.approved", "transfer.rejected", "transfer.delivered", "transfer.completed",
      "settlement.requested", "settlement.acknowledged", "settlement.reconciled",
      "escrow.release.requested", "escrow.release.completed",
      "insurance.settlement.requested", "insurance.settlement.completed",
      "vault.settlement.requested", "vault.settlement.completed",
      "nostro.settlement.created", "nostro.settlement.completed",
      "vostro.reconciliation.started", "vostro.reconciliation.completed"
    ]
  },
  "deployment": {
    "replaceExistingUI": true,
    "retainBrandIdentity": true,
    "enableRBAC": true,
    "enableSettlementMonitoring": true,
    "enableEscrowSettlement": true,
    "enableInsuranceVaultSettlement": true,
    "enableNostroVostroSettlement": true,
    "enableUniversalTransferForms": true,
    "publishTarget": "Production",
    "rollbackSupported": true
  }
}
```

### 2.1 Current Functional Handoff

The following is the complete latest owner-supplied JSON, normalized only by removing
standalone line numbers and presentation whitespace. `READY_FOR_IMPLEMENTATION` is
the supplied specification status, not a verified production-readiness result.

```json
{
  "project": {
    "name": "KoreBank 2.0 Unified Banking Platform",
    "version": "2.0.0",
    "status": "READY_FOR_IMPLEMENTATION",
    "identityProvider": "KoreID"
  },
  "authentication": {
    "sso": true,
    "mfa": true,
    "passkeys": true,
    "deviceTrust": true
  },
  "ui": {
    "preserveBranding": true,
    "preserveColorScheme": true,
    "replaceExistingLayout": true,
    "mobileFirst": true,
    "responsive": true,
    "headerNavigation": true,
    "sidebarNavigation": true
  },
  "navigation": {
    "header": ["Dashboard", "Accounts", "Payments", "ETransfer", "Cards", "Payroll", "Vault", "Support", "Profile"]
  },
  "roles": {
    "Employee": {
      "modules": ["Dashboard", "Accounts", "Payments", "ETransfer", "Cards", "Payroll", "Vault", "Support", "Profile"]
    },
    "Manager": {
      "inherits": "Employee",
      "modules": ["Team", "Approvals", "Budgets"]
    },
    "BusinessUser": {
      "modules": ["Business", "Merchant", "Invoices", "Corporate"]
    },
    "Treasury": {
      "modules": ["Treasury", "Liquidity", "Settlement", "FX", "Funding", "Escrow", "Nostro", "Vostro", "InsuranceVault"]
    },
    "Compliance": {
      "modules": ["AML", "KYC", "Monitoring", "Audit"]
    },
    "Administrator": {
      "modules": ["Users", "Roles", "Security", "Integrations", "System"]
    }
  },
  "pages": {
    "Dashboard": {
      "route": "/dashboard",
      "widgets": ["AvailableBalance", "RecentTransactions", "NextPayroll", "QuickActions", "Notifications", "CardStatus", "SavingsGoals", "DeliveryMonitoring"]
    },
    "Accounts": {
      "route": "/accounts",
      "sections": ["Checking", "Savings", "JointAccounts", "Statements", "Documents", "Analytics", "Beneficiaries", "LinkedAccounts"]
    },
    "Payments": {
      "route": "/payments",
      "sections": ["SendMoney", "RequestMoney", "BillPayments", "ScheduledPayments", "Payees", "TransferHistory"]
    },
    "ETransfer": {
      "route": "/etransfer",
      "sections": ["Send", "Receive", "RequestMoney", "AutoDeposit", "PendingTransfers", "History"]
    },
    "Cards": {
      "route": "/cards",
      "sections": ["DebitCards", "CreditCards", "VirtualCards", "CardControls", "Transactions"]
    },
    "Payroll": {
      "route": "/payroll",
      "sections": ["Payslips", "PayrollHistory", "TaxDocuments", "Benefits", "DirectDeposit"]
    },
    "Vault": {
      "route": "/vault",
      "sections": ["EmergencyFund", "EducationFund", "VacationFund", "RetirementFund", "HomeFund"]
    },
    "Support": { "route": "/support" },
    "Profile": { "route": "/profile" },
    "Team": { "route": "/team" },
    "Approvals": { "route": "/approvals" },
    "Budgets": { "route": "/budgets" },
    "Business": { "route": "/business" },
    "Treasury": { "route": "/treasury" },
    "Escrow": { "route": "/escrow" },
    "InsuranceVault": { "route": "/insurance-vault" },
    "Nostro": { "route": "/nostro" },
    "Vostro": { "route": "/vostro" },
    "Compliance": { "route": "/compliance" },
    "Administration": { "route": "/admin" },
    "OperationsDashboard": { "route": "/operations" }
  },
  "formsEngine": {
    "name": "Universal Transfer Forms",
    "enabled": true,
    "integrations": ["KoreBank", "KoreOne", "Payroll", "Treasury", "Merchant", "CRM", "NCD"],
    "features": ["TransferSubmission", "ApprovalRouting", "TrackingTimeline", "DeliveryMonitoring", "AuditTrail", "ExceptionManagement"]
  },
  "payments": {
    "features": ["SendMoney", "RequestMoney", "InternalTransfer", "ExternalTransfer", "WireTransfer", "WiseTransfer", "ApplePay", "GooglePay", "QRCodePayments", "EmailTransfer", "SMSTransfer", "KoreIDTransfer"]
  },
  "accounts": {
    "features": ["Balances", "Transactions", "Statements", "Documents", "Analytics", "Beneficiaries", "LinkedAccounts"]
  },
  "settlementMonitoring": {
    "enabled": true,
    "timelineStages": ["Authenticated", "Validated", "Approved", "Submitted", "Acknowledged", "Delivered", "Reconciled", "Completed", "Audited"]
  },
  "escrow": {
    "enabled": true,
    "features": ["EscrowAccounts", "EscrowHolds", "EscrowReleases", "SettlementTracking", "Reconciliation"]
  },
  "insuranceVault": {
    "enabled": true,
    "features": ["CoverageTracking", "ReserveManagement", "SettlementProtection", "ReimbursementTracking", "AuditControls"]
  },
  "nostro": {
    "enabled": true,
    "features": ["CorrespondentBanking", "CrossBorderVisibility", "LiquidityTracking", "MultiCurrencyBalances"]
  },
  "vostro": {
    "enabled": true,
    "features": ["InboundSettlementTracking", "PartnerBankAccounts", "Reconciliation", "AuditReporting"]
  },
  "deliveryMonitoring": {
    "enabled": true,
    "widgets": ["PendingTransactions", "DelayedDeliveries", "SettlementExceptions", "EscrowItems", "InsuranceCoverageCases", "NostroBalances", "VostroReconciliation", "OperationalAlerts"]
  },
  "security": {
    "framework": "Q.U.E.S.T",
    "controls": ["RBAC", "ZeroTrust", "MFA", "Passkeys", "ConditionalAccess", "DeviceTrust", "AuditLogging"]
  },
  "integration": {
    "eventBus": "Azure Service Bus",
    "identity": "KoreID",
    "notifications": "Microsoft Teams"
  },
  "deployment": {
    "replaceLegacyPortal": true,
    "retainBranding": true,
    "enableRBAC": true,
    "enableFormsEngine": true,
    "enableMonitoring": true,
    "enableAuditLogging": true,
    "rollbackSupported": true,
    "targetEnvironment": "Production"
  }
}
```

### 2.2 Bryan Implementation Notes (Binding Delivery Requirements)

1. Preserve current KoreBank branding and colors.
2. Replace the existing navigation model completely.
3. Use top-header navigation as the primary user experience.
4. Use contextual left-sidebar navigation per module.
5. Enforce all visibility through RBAC, with independent server-side authorization.
6. Deploy Accounts and Payments APIs under `/api/v2`.
7. Keep Treasury, Compliance, and Admin modules hidden unless the role permits access.
8. Use KoreID as the single identity provider.
9. Route platform events through Azure Service Bus.
10. Enable audit logging for all money movement operations.

Route and permission questions remain explicit: `OperationsDashboard` has no supplied
role mapping; `Compliance` and `Administration` are page containers rather than role
module names. Their child-to-container visibility mapping needs an approved contract.
Several role modules have no individual page route, including `Merchant`, `Invoices`,
`Corporate`, `Liquidity`, `Settlement`, `FX`, `Funding`, and the compliance/admin child
modules. Do not invent routes or grant access merely because a page is declared.
Only Manager inherits Employee; no other inheritance or administrator superuser
permission is supplied. Role extensions must be reachable through authorized
navigation without exposing restricted modules to other users.

## 3. Repository Anchors and Target Architecture

The following are inspected source references, not live health evidence:

- [Portal contract tests](../../services/banking-portal/tests/test_korebank_contract.py)
  assert a standalone KoreBank identity, dedicated digest-pinned image, canonical
  `korebank.korenet.cloud` host, backend read routes, and review-only transfer submission.
- [Banking BFF controller](../../KoreNet.API/Controllers/CoreLedgerAccountsController.BankingBff.cs)
  is the backend integration anchor identified by those tests.
- [Portal route map](../../services/banking-portal/api_routes.py) is the route compatibility anchor.
- [Fleet inventory](../../config/fleet/service-inventory.option3.yaml),
  [shared contract](../../config/fleet/hybrid-shared-contract.option3.yaml), and
  [adapter profiles](../../config/fleet/service-adapter-profiles.option3.yaml)
  define the repository's inventory-driven integration baseline.

Target composition: responsive KoreBank shell -> shared form/view contracts ->
authenticated banking BFF -> existing domain adapters -> authoritative domain
services. Domain events feed monitoring, reconciliation projections, and audit.
Do not introduce a parallel ledger or duplicate settlement execution engine in the UI.
Channels share validation and contracts, while retaining domain-specific adapters.

Separate account balances, reservations, settlement state, bank delivery evidence,
insurance coverage, and reconciliation results. A vault record or displayed balance
is not proof of available bank funds. Every projection includes provenance and an
as-of timestamp; unavailable data is not rendered as zero or success.

## 4. Experience, Identity, and RBAC

- Replace the portal layout while preserving approved existing colors and logo.
  Capture a brand baseline before implementation; reuse existing assets and tokens.
- Implement the header entries and sidebar from section 2 using a shared navigation
  registry. Support direct links, active state, browser history, keyboard navigation,
  visible focus, and a mobile drawer without horizontal page overflow.
- Test narrow/mobile and desktop layouts, long names, validation errors, loading,
  empty, stale, denied, and dependency-unavailable states. Target WCAG 2.2 AA as a
  proposed acceptance baseline, subject to product approval.
- KoreID is the identity provider. SSO, MFA, passkeys, conditional access, and device
  trust must be validated by the trusted identity layer, not client-side flags.
  Verify session expiry, revocation, logout, CSRF protection for cookie sessions,
  audience/issuer validation, and step-up requirements for sensitive actions.
- The supplied role lists specify navigation visibility, not executable permissions.
  Section 2.1 explicitly makes Manager inherit Employee. No other inheritance is
  specified; Administrator does not implicitly approve transfers. Resolve permissions server-side for
  every action, tenant, account, resource, and value band. Deny absent permissions.
- Define separate view, create-review, approve, administer, and recovery permissions.
  Maker-checker separation prevents self-approval. Changes to actual grants require
  the existing approval process; this specification grants no permissions.
- Accounts, payments, ETransfer, cards, payroll, and savings vaults must cover every
  listed feature. Sensitive card/PIN workflows use an approved provider surface;
  raw PINs and full card credentials must never enter logs or audit payloads.
- WiseTransfers, ApplePay, GooglePay, and QRCodePayments require independently
  verified provider contracts. Feature intent alone does not establish availability.
  Email/SMS destinations require verified recipient resolution; do not infer identity.
- AutoDeposit, AutoSave, and RoundUpSavings require explicit customer mandates and
  policy. Round-up is a separately authorized savings calculation, never silent
  alteration or rounding of a submitted payment amount.

## 5. Universal Transfer Forms and API Contracts

One versioned schema and validation pipeline serves all channels and transfer types
in section 2. Schema extensions are rail-specific and must not bypass common checks.

| Required field | Target validation and behavior |
| --- | --- |
| SourceAccount | Opaque account ID; authorized ownership/delegation; eligible currency and source category. |
| Destination | Typed, verified beneficiary/account/wallet/recipient reference; rail-specific validation. |
| TransferType | Exact supported enum; compatible channel, source, destination, and rail. |
| Amount | Positive decimal string; exact decimal arithmetic; reject excess currency precision, overflow, and invalid formats. |
| Currency | Supported currency code from authoritative configuration; no inferred conversion. |
| Reference | Required bounded text; preserve original value; encode safely for each output context. |
| ApprovalRouting | Server-resolved policy and version; reject client requests that weaken approver requirements. |

Proposed form flow: enter -> validate -> review -> submit for review -> track.
Render fees, FX quote source/expiry, debit/credit currency and totals where applicable.
Changes to amount, destination, source, quote, or policy invalidate affected approvals
and require revalidation. Persist drafts only with an approved retention/privacy policy.
Double clicks, retries, and navigation retries must not duplicate a transfer review.

### API Surface

Accounts and Payments APIs must be published under `/api/v2`, as required by the
owner's implementation notes. Specific resource paths and HTTP methods still need
versioned OpenAPI contracts; the prefix alone is not a complete API definition.

Preserve existing read-route compatibility asserted by the portal tests:
`/api/banking/accounts`, `/api/banking/transactions`, `/api/banking/cards`,
`/api/payment-rails`, `/api/currencies`, `/api/banking/fx/rates`, and
`/api/banking/fx/convert`. These are source-contract references, not live probes.

The following are target operations, not assertions that endpoints already exist:

| Domain | Required operations and contract |
| --- | --- |
| Accounts | Authorized list/detail, balances with as-of/source, statements, analytics, beneficiaries, linked-account relationships. |
| Payments | Validate, create review, retrieve review/status, approval history, delivery evidence, paginated transfer history. Submission does not mean execution. |
| Approvals | Resolve routing, record authorized decisions, reject stale policy/resource versions, expose outstanding decisions. |
| Settlement | Read source eligibility, status, acknowledgements, delivery evidence, exceptions, and reconciliation evidence. |
| Recovery | Prepare action-specific requests/proposals with preconditions, risk, evidence, and approval requirements; never generic force-write endpoints. |
| Supporting modules | Card provider actions, payroll documents, savings mandates, escrow, coverage, treasury, and correspondent-account views through owning services. |

Before implementation sign-off, publish versioned OpenAPI contracts with actual
method/path mappings, `operationId`, `x-ms-visibility`, authorization requirements,
request/response/error schemas, pagination, concurrency, and idempotency semantics.
Use opaque resource IDs and decimal strings for money. Define `tenantId`,
`correlationId`, `causationId`, authenticated actor, and source channel throughout.
Never accept a caller's tenant header as sufficient authorization.

Mutations require a scoped idempotency key and request hash: same key/same payload
returns the recorded outcome; same key/different payload is rejected. Persist
deduplication across restarts and define retention against the replay horizon.
Use resource versions for concurrent updates. Errors distinguish authentication,
authorization, validation, conflict, rate limit, and dependency failure without
leaking account existence. Never return success for an unavailable provider.

## 6. Settlement, Vaults, and Correspondent Controls

### Lifecycle and Evidence

Use section 2.1's `settlementMonitoring.timelineStages` for the displayed timeline:
`Authenticated -> Validated -> Approved -> Submitted -> Acknowledged -> Delivered ->
Reconciled -> Completed -> Audited`. This supersedes earlier display-stage names and
ordering. Mapping existing domain events such as `SettlementRequested`,
`BankAcknowledged`, and `AuditRecorded` to this timeline still requires a reviewed
adapter contract; the display sequence does not replace the domain state machine.

Approval does not prove execution; `Acknowledged` does
not prove `Delivered`; and `Delivered` does not prove `Reconciled`. Progress requires
authenticated source evidence linked to the same transaction, amount, currency,
and counterparty. `Completed` requires the agreed delivery, reconciliation, and
audit conditions. `Audited` is a timeline milestone, not permission to defer
audit until completion: each transition must already have durable audit evidence.

Define rejected, cancelled, failed, expired, and indeterminate outcomes alongside
the supplied happy path. These are proposed extensions requiring contract approval.
Timeouts produce uncertainty or exceptions, never inferred delivery or automatic
resubmission. Partial settlement and returns require explicit business rules.
Enforce legal transitions and aggregate versions; quarantine contradictory evidence.

### Source-Specific Requirements

| Area | Required controls and evidence |
| --- | --- |
| CustomerAccount / SettlementAccount / TreasuryAccount | Account authority, exact available-funds evidence, reservation concurrency, currency eligibility, and approval policy. |
| EscrowAccount | Hold terms, release conditions, parties, expiry/dispute state, approvals, reservation linkage, release evidence, and reconciliation. No duplicate release. |
| InsuranceVault | Policy version, coverage type, covered event evidence, exclusions, limits, available cover, unique claim, reimbursement and recovery tracking, immutable audit. |
| ReserveVault / TreasuryVault | Mandate, source availability, authorized allocation, reservation/release evidence, settlement linkage, and reconciliation; prevent double funding across vaults. |
| NostroAccount | Correspondent identity, currency, statement balance/as-of, liquidity policy, FX evidence, cross-border status, cutoffs, and reconciliation. |
| VostroAccount | Partner identity, inbound evidence, authorized interbank scope, statement matching, reconciliation exceptions, and audit. |

`selfSettlement: true` remains the owner's product requirement. It does not define
an authorization mechanism. The initial engineering contract supports deterministic
coverage assessment, claim proposals, reimbursement tracking, and status observation.
Live automatic insurance settlement requires an explicitly approved mandate and
execution contract under existing governance. A failed delivery signal alone must
not initiate a second payment, and later original delivery must trigger duplicate
compensation review. No agent gains autonomous treasury or financial authority.

## 7. Force Settlement and Operations Recovery

Integrate the existing portal through its verified identity, route, and API contracts;
do not duplicate it or invent a production URL. Endpoint inventory and owner review
are release prerequisites. Preserve transaction context and correlation across
navigation without passing tokens or sensitive identifiers in URL query strings.

Cover every feature and recovery action in section 2. `ForceResettle`,
`ForceSettlement`, and `ForceReconcile` are business labels, not bypass permissions.
`PACS028Tracking` reports status-request progress; it is not delivery/finality evidence.

Every recovery request includes original transfer/settlement IDs, current resource
version, evidence, reason, intended effects, duplicate-risk assessment, approval
policy, and an action-specific idempotency key. Requery uncertain provider outcomes
before considering resubmission. Resync and reconciliation must not manufacture
acknowledgements, change source statements, or mark missing funds delivered.

For an AI-triggered irreversible action, return a proposal only, with
`registered:false` and `executed:false` unless registry evidence proves otherwise.
Require the existing executor, exact `CONFIRM RUNBOOK EXECUTION: <runbookId>` phrase,
and passing PNR preflight; never self-issue confirmation. Include immutable script
and parameter-schema hashes, tenant, correlation/causation IDs, expiry, preconditions,
effects, risk, approval bindings, rollback/compensation and verification plans.
Financial effects cannot be undone by a software rollback.

## 8. Monitoring, Reconciliation, Audit, and EventBus

Implement all delivery widgets and tracking stages in section 2. Each widget must
state scope, filters, source timestamp, freshness, currency/unit, and evidence link.
Do not aggregate different currencies without an explicitly sourced conversion.
Separate empty results from unavailable/stale data. Support drill-down to exceptions,
approvals, acknowledgement artifacts, delivery evidence, and reconciliation records.

Reconciliation matches authoritative internal records to approved external evidence
using stable identifiers, amount, currency, and policy-defined value dates. Unmatched,
duplicate, partial, contradictory, and late records remain visible exceptions.
Do not infer ownership from similar account names or silently correct source data.
Statement finality, tolerances, schedules, and manual resolution policy need sign-off.

All event names in section 2 are required vocabulary. Before implementation, assign
each a producer, trigger, schema version, topic, consumer, authorization policy, and
replay behavior. Additional failure/cancellation/hold/approval events must be reviewed
as contract extensions; the supplied list does not cover every failure path.

Every envelope includes `eventId`, `eventType`, `schemaVersion`, `tenantId`,
`correlationId`, `causationId`, `timestampUtc`, source, actor reference, aggregate ID
and version, and a minimized payload. Preserve source timestamps/time zones and
separate occurrence time from ingestion time. Completion events require durable
domain evidence; emitting an event does not establish financial truth.

Use a transactional outbox or the owning service's equivalent durable publication
mechanism so committed state cannot silently lose its audit/event record. Consumers
must be idempotent, retry-safe, out-of-order aware, and dead-letter compatible.
Define bounded retry, backoff, poison-message quarantine, replay authorization, and
replay observability. Do not promise transport-level exactly-once delivery.

Audit all categories in section 2, plus denials, failed validation, policy decisions,
recovery attempts, and administrative changes. Store immutable, tamper-evident
records with actor, policy version, outcome, evidence references and change hashes;
restrict access and apply approved retention. Redact raw account numbers, tokens,
PINs, secrets, and unnecessary PII. Audit failure must not permit an unrecorded action.

Route structured errors with correlation ID, severity, timestamp, and source:
payment errors -> `korenet-payment-errors`; settlement errors ->
`korenet-settlement-errors`; compliance errors -> `korenet-compliance-errors`;
infrastructure errors -> `korenet-infrastructure-errors`; vault/auth errors ->
`korenet-vault-errors`. Notify Teams through the established alert path. A bus or
alert outage must be visible with durable retry evidence, never silently ignored.

## 9. Q.U.E.S.T and Production Delivery

Q.U.E.S.T acceptance covers every supplied control: RBAC, ZeroTrust, MFA, Passkeys,
ConditionalAccess, DeviceTrust, FraudMonitoring, and ImmutableAuditTrail. Validate
negative cases, revoked sessions, forged claims, tenant/account isolation, unauthorized
approvals, replay, and unavailable policy dependencies. Maintain existing kill-switch,
PNR, and agent execution boundaries without modifying them in this work package.

Production is the requested publication target, not a deployment instruction issued
by this document. Derive host, namespace, probes and adapter expectations from the
fleet inventory. The existing rollout reference is
[RB-KOREBANK-SITE-ROLLOUT-001](../../config/runbooks/RB-KOREBANK-SITE-ROLLOUT-001.yaml);
its current registration, parameters, and applicability must be verified before use.

Release configuration must separate UI visibility from backend capability readiness
and from execution authority. Target flags do not enable an unverified integration.
Require validated configuration, secret references through Key Vault/Workload
Identity, no inline credentials, non-root workloads, resource limits, and read-only
root filesystems where supported. Verify startup/readiness/liveness behavior and
dependency failures rather than relying only on a root-page HTTP 200.

Required release evidence: reviewed source SHA, passing scoped and integration tests,
immutable image digest, SBOM hash, vulnerability-policy result, provenance/signer,
registry digest, deployed digest, rollout health, and release receipt. All digests
must agree. Record DNS/ingress agreement and trusted hostname/TLS validation, including
TLS 1.3+, SAN, chain, expiry and an approved lifetime threshold. Do not bypass checks.

Use a reviewed rollout plan with baseline capacity, HPA/PDB assessment, health gates,
compatible expand/contract migrations, and staged authenticated workflow probes.
Record a restorable prior image/configuration, schema compatibility, rollback triggers,
recovery verification and receipt. Rollback must preserve audit and in-flight work and
must not replay financial commands. RTO/RPO, SLOs and capacity margins require owner
approval; no numeric targets were supplied.

## 10. Requirement Traceability and Acceptance

All rows are target acceptance criteria, with verification pending.

| ID | Original package capability | Acceptance evidence |
| --- | --- | --- |
| KB-01 | New KoreBank 2.0 UI | Approved brand baseline, replacement layout, responsive and accessible browser tests; all six module feature lists covered. |
| KB-02 | Header + Sidebar Navigation | Exact header order, role-visible sidebar, direct-link/history/mobile/keyboard tests. |
| KB-03 | RBAC Architecture | Approved action matrix; server-side tenant/account denials; maker-checker and stale/revoked session tests. |
| KB-04 | Universal Transfer Forms Engine | Every supplied channel and transfer type mapped; required-field, rail, decimal, quote expiry and duplicate-submission tests. |
| KB-05 | Payments & Accounts APIs | `/api/v2` OpenAPI, route compatibility, auth/pagination/error contracts; review-only submission verified. |
| KB-06 | Escrow Settlement | Hold/release-condition, dispute, authorization, duplicate-release and reconciliation scenarios. |
| KB-07 | Self-Settling Insurance Vault | Coverage/exclusion/limit and duplicate-claim tests; approved self-settlement mandate before live activation. |
| KB-08 | Treasury Vault Settlement | Mandate, exact funds/reservation, double-funding, settlement evidence and reconciliation tests. |
| KB-09 | Nostro/Vostro Settlement Controls | Currency/correspondent isolation, statement freshness, FX provenance and unmatched-item tests. |
| KB-10 | Force Settlement Portal Integration | Verified portal adapter, retained identity/context, all named features, no force-action bypass. |
| KB-11 | Delivery Monitoring Dashboard | All widgets; empty/stale/error states; bank acknowledgement distinguished from delivery. |
| KB-12 | Reconciliation Tracking | Approved state mapping; partial/late/duplicate/mismatch cases; evidence-linked timeline. |
| KB-13 | Full Audit Trail | Every audit category, denials and failures; immutable evidence, redaction, access and retention tests. |
| KB-14 | EventBus Integration | Every supplied event contract; producer/consumer tests; outbox, retry, dedupe, ordering, DLQ and replay tests. |
| KB-15 | Q.U.E.S.T Security Controls | Every supplied control, negative authorization tests, unchanged execution gates and fail-closed dependency tests. |
| KB-16 | Production Deployment Configuration | Reviewed inventory/configuration, matching release digests, DNS/TLS and authenticated probes, exercised rollback evidence. |

Cross-cutting recovery acceptance exercises all nine supplied `operationsRecovery`
actions against approved scenarios, including uncertain outcomes and repeated
requests. No acceptance test may execute unapproved live financial actions.

## 11. Decisions Required Before Activation

| Decision | Proposed accountable function | Blocked scope |
| --- | --- | --- |
| Domain-event mapping to section 2.1 timeline; partial/return/failure states | Product + settlement engineering | State-machine adapters and timeline evidence mapping. |
| Role/page container mapping, OperationsDashboard access, unspecified child routes, resource scope, value bands, approver quorum and delegation | Identity/security + business owner | Remaining navigation contracts, executable RBAC policy and sensitive actions; Manager inheritance is already specified. |
| Insurance mandate, coverage limits/exclusions, claim adjudication and late-delivery recovery | Insurance/treasury + compliance | Live self-settlement activation. |
| API method/path mappings, owning services, existing force portal contracts and provider eligibility | API/domain owners | Production adapter activation. |
| Currencies, precision, FX/fee policy, cutoffs, source eligibility and recipient verification | Treasury/payments | Financial validation and rail onboarding. |
| Savings mandates and exact round-up calculation/consent | Product + compliance | AutoSave, RoundUpSavings and AutoDeposit activation. |
| Reconciliation tolerances, evidence finality and exception resolution | Reconciliation owner | Reconciled/Completed transitions. |
| Event schemas/topics, failure extensions, retention and replay horizon | Event platform + audit | Event contract publication and audit sign-off. |
| Brand baseline, service SLOs, RTO/RPO, capacity margins and TLS lifetime threshold | Product + operations/security | Final UX and production acceptance. |

The source does not establish these values. Do not estimate them or encode defaults
that could authorize financial effects. Engineering of unaffected UI, review,
observability, contracts and tests can proceed while decisions are resolved.

## 12. Delivery Sequence and Completion Definition

1. Baseline: inventory existing routes, assets, source contracts and adapters;
   resolve lifecycle and permission decisions; assign owners and approval records.
2. Experience: implement shell/navigation, KoreID integration, role-aware views,
   and the complete module feature surfaces with explicit readiness states.
3. Shared contracts: implement form schemas, review APIs, validation, idempotency,
   approval projections and compatibility tests across every channel.
4. Observability: integrate settlement, escrow, insurance, treasury, nostro/vostro,
   recovery views, delivery timeline, reconciliation, durable events and audit.
5. Controlled integration: validate approved domain/provider adapters, mandates,
   negative authorization cases, replay behavior and recovery scenarios without
   granting agents financial execution authority.
6. Release: produce the evidence bundle, complete security and product sign-off,
   perform the governed production handoff, and verify rollback and deployed parity.

Completion requires all KB-01 through KB-16 evidence, every supplied feature/event/
action mapped to implementation and tests, resolved activation decisions, and an
accepted production release receipt. A passing document check, green build, rendered
dashboard or enabled flag alone cannot establish ecosystem readiness.

## 13. Internal OmegaFinal Implementation Slice

Internal candidate identifier: `2.0.0+omegafinal`; public project version remains
`2.0.0`. This identifier does not imply release approval or ecosystem completion.

Implemented locally:

- Shared exact-role module visibility, explicit Manager inheritance, primary header
  and contextual sidebar; current branding retained. Existing aliases remain usable
  behind the same module authorization checks as canonical routes.
- Canonical `/dashboard`, `/accounts`, `/payments`, `/vault`, and `/payroll` routes.
  Payroll currently exposes the existing readiness view, not the full payslip suite.
- Authenticated read adapters at `/api/v2/accounts`,
  `/api/v2/accounts/transactions`, and `/api/v2/payments/options`, using the existing
  BFF. Owner identity comes from authenticated claims, never the query string.
- `/api/v2/navigation` exposes the role-filtered implemented route inventory and
  unwired modules, with `implementationStatus: PARTIAL` and no execution authority.
- Mandatory denial incident routing uses existing Service Bus/Teams adapters and
  fails closed when routing fails. Versioned responses use `no-store`; malformed
  collections are errors rather than invented empty results or zero balances.
- [OpenAPI read contract](../../services/banking-portal/openapi.v2.yaml) defines the
  implemented API only. [Runtime regression tests](../../services/banking-portal/tests/test_korebank_views.py)
  cover module denials, aliases, identity binding, limits and unavailable data.

Activation blockers and remaining implementation:

- Validate KoreID-only identity integration, trusted role claim provisioning, SSO,
  MFA, passkeys, device trust, and revocation end to end. Legacy `banking_user`,
  generic admin roles, email allowlisting and mTLS identity alone do not imply an
  Employee or Administrator module grant in the new model.
- Complete ETransfer, Profile, Support, manager/business/compliance/treasury surfaces,
  child sections, OperationsDashboard authorization and real domain adapters. A
  listed module in the functional handoff is not a working endpoint.
- Complete universal forms, review API idempotency, durable money-operation audit,
  settlement/escrow/insurance/nostro/vostro evidence projections and provider readiness.
  The current payment path submits to the existing review service, not execution.
- Wire and verify consumers across KoreOne, payroll, CRM, NCD, merchant services,
  gateways, control planes, Teams/M365, Fabric and agent tools using reviewed adapters.
  No agent manifests, grants, or live configuration were changed by this slice.
- Produce source/image/provenance and rollback evidence before production rollout.
  Local fixture tests are not live Service Bus, Teams, identity or deployment evidence.

Local verification (2026-09-10): the portal test suite passes, including route,
authorization, OpenAPI inventory, incident fan-out and platform-handoff checks.
Playwright checked Accounts, Payments and Dashboard at 1440px and 390px widths:
no document overflow or sidebar/content overlap; mobile disclosure and contextual
Transactions navigation worked. Accounts screenshots were captured and inspected.
All browser records were synthetic fixtures; incident delivery was mocked. These
checks do not establish production identity, provider or financial readiness.

## 13. CRM Admin Forms Implementation

The CRM suite now includes a source-level **Service Desk > Admin Forms** entry,
also addressable through `/#admin-forms`. The menu and catalogue are restricted to
the existing `admin`, `superadmin`, and `crm_admin` roles; no role grants are changed.

- [Catalogue](../../services/crm-portal/admin_forms.py): bundles the complete owner
  payload for packaging with the CRM service; serves it through authenticated
  `GET /api/admin-forms/korebank` with `Cache-Control: no-store`.
- [Editor](../../services/crm-portal/templates/admin_forms.html): exposes every
  payload section as draft forms with boolean controls, ordered lists, text fields,
  schema validation, reset, JSON import/export, and unsaved-change protection.
- Transfer Review Draft captures all seven required fields and the supplied transfer
  types; export preserves the decimal amount as text and explicitly records
  `submitted:false` and `financialExecution:false`. Currency precision, source
  eligibility, beneficiary verification and approval routing remain server-side
  checks for a future submission integration, not claims made by draft validation.
- Existing CRM accounts, payments, vaults, nostros, vostros, payroll and audit
  views are linked from the workspace. Mobile uses a section selector and drawer.
- [Regression tests](../../tests/test_crm_control_panel.py) cover access denial,
  menu visibility, exact payload parity, registration and rejection of mutation.

Drafts remain in page memory until exported; they are not persisted to a database
or applied to running services. Imports must match the complete contract and
cannot change executable permissions, publish events, invoke recovery actions,
or enable settlement. The bundled catalogue has a parity test against section 2;
changes to either source require updating both in the same reviewed change.

The configuration editor remains draft-only. The operational extension below
adds server-side request intake separately; it does not turn configuration edits
into executable policy or deployment changes.

## 14. Operational Request Integration

Admin Forms now opens **KoreBank Operations** by default. Configuration drafts
remain accessible as a separate view. This is operational case intake, not
payment execution and not an approval-engine substitute.

The [operational contracts and store](../../services/crm-portal/operational_forms.py)
and [operational UI](../../services/crm-portal/templates/operational_forms.html)
cover Universal Transfer, Account Administration, ETransfer, Card Administration,
Payroll Request, Savings Vault, Settlement Request, Escrow Hold / Release,
Insurance Claim, Treasury Vault Settlement, Nostro Operations, Vostro Operations,
Settlement Recovery, Force Settlement Review, Reconciliation Exception, Delivery
Investigation, Audit Evidence Request, Security Review, Integration / Event Routing,
and Release Review.

### Submission and Tracking

| Endpoint | Contract |
| --- | --- |
| `GET /api/admin-forms/operations` | Admin-only field catalogue and registered integration-route evidence; registration is not a health probe. |
| `POST /api/admin-forms/requests` | Validated `workflow`, `values`, UUID `idempotencyKey`; creates an OPEN service-desk case, never a financial instruction. |
| `GET /api/admin-forms/requests` | Most recent 100 operational cases, with reference, status, desk and creation time. |
| `GET /api/admin-forms/requests/{requestId}` | Original intake and case-event timeline. |
| `POST /api/admin-forms/requests/{requestId}/notifications` | Attempt pending EventBus/Teams delivery and persist channel outcomes; no target financial execution. |

The production adapter uses existing `crm_cases` and `crm_case_events` tables.
Case creation, original intake audit, and notification-pending record share a
database transaction. A transaction-scoped advisory lock serializes a request key.
The original intake fingerprint is stored in the creation audit event, not read
back from an editable case description. Same-key/same-actor/same-payload replay
returns the existing case; changed payloads or actors return conflict. Audit-write
failure rolls back case creation. All SQL inputs are parameterized.

Server validation preserves exact decimal text, checks required fields, option
sets, reference UUIDs, currency syntax, and immutable release hashes. These checks
do not establish resource ownership, available funds, evidence validity, coverage,
currency eligibility or approval authority; those remain domain-review duties.
Authenticated admin roles are enforced before storage. Explicit foreign tenant
claims and cross-origin browser writes are rejected. Treasury, nostro and vostro
requests route to the existing TREASURY_OPS desk; other requests use OPS or SUPPORT.

### Notifications and Ecosystem Boundaries

The browser attempts notifications after receiving a durable case receipt. A saved
pending event remains available when the browser closes or delivery fails. The
timeline exposes each channel result and a retry action; there is no new background
dispatcher in this change. Successful previously recorded channels are skipped on
retry. Notification delivery is at-least-once: a crash after delivery but before
recording its result can cause redelivery. Consumers must deduplicate `eventId`.

Operational EventBus publication uses `DefaultAzureCredential` and
`SERVICEBUS_FULLY_QUALIFIED_NAMESPACE`. Its topic is the existing
`CRM_CASE_EVENTBUS_TOPIC` (default `crm-case-events`). Teams uses the existing
`CRM_CASE_TEAMS_WEBHOOK` secret reference. No credentials or grants are created by
this change. Missing configuration returns `not_configured`; errors return `failed`
or an explicit unknown outcome. Event envelopes contain reference IDs and routing
metadata, not account details, request instructions or raw financial evidence.
Infrastructure failures route to `korenet-infrastructure-errors` and the configured
Teams alert path. External delivery failure never deletes the submitted request.

Topology, service/agent directory, orchestration catalogue, payment monitoring,
nostro and vostro routes are exposed only when registered in the CRM application.
They are discovery/read links, not proof of health or successful fan-out. The
existing ecosystem fan-out helper is a local notify-only ledger; this change does
not misrepresent it as remote execution or confirmed delivery to all fleet agents.

### Verification and Remaining Gates

[Operational tests](../../tests/test_crm_operational_forms.py) cover every schema,
exact amounts, access denial, tenant/origin checks, fingerprint binding, transactional
rollback and replay, notification partial failure, channel retry suppression, and
existing-schema compatibility. Persistence behavior is tested with a transaction
double, not a live PostgreSQL instance. Browser checks use a synthetic local fixture
and do not verify production writes or external delivery.

Full-system acceptance remains pending: live PostgreSQL integration/concurrency,
Workload Identity grants and namespace/topic wiring, Teams delivery, consumer
subscriptions and processing evidence, domain-specific approval adapters, provider
and bank contracts, immutable audit-storage guarantees, financial execution gates,
automated notification dispatch, and the governed production release. No production
rollout or financial execution was performed. Sections 10-12 still define the
conditions for calling the consolidated ecosystem complete.

## 15. Human Banking Review Adapter

The Universal Transfer request now exposes **Submit to checker review** after
case intake. `POST /api/admin-forms/requests/{requestId}/banking-review` requires
the original authenticated human's stable identity and email; it does not accept
a deployment envelope or call a runbook. The server resolves the destination
from an active, tenant-scoped, screened CRM beneficiary and preserves decimal text.

[Banking review transport](../../services/crm-portal/banking_review.py) uses the
banking portal's existing LICK signature contract and secret references:
`KORENET_API_URL`, `LICK_HMAC_KEY`, `BANKING_INTERNAL_TOKEN`, and optionally
`KORENET_SERVICE_SECRET`. Redirects are rejected; public endpoints require HTTPS.
Credential values are neither created nor exposed by this implementation.

Before dispatch, CRM checks authenticated
`GET /api/banking/transfer-review/contract` for version 2 and source-account
validation. The API verifies the supplied `source_account_id` against the linked
account's currency and originating user's ownership mapping. The source ID is
retained by the existing delegated-authority approval service. Existing portal
callers that omit source ID retain their previous API contract.

`BANKING_REVIEW_STARTED` is recorded under a database lock before the outbound
request. A confirmed upstream response records `BANKING_REVIEW_CREATED`, including
the actual approval ID, policy band, required approvers/count, expiry, and
`financialExecution:false`. An already-recorded receipt is returned without another
POST. If dispatch started but no receipt was recorded, another dispatch is refused:
operator reconciliation is required. The upstream API does not supply a durable
idempotent-create or by-correlation lookup contract, so automatic retry would risk
duplicate checker reviews. Domain approval notifications remain owned by the
existing approval service.

The CRM UI displays the checker receipt in the case timeline and disables duplicate
submission. Case OPEN status and bank pending-checker status remain separate. This
adapter creates a review, not payment execution or settlement finality. Other domain
forms are not mapped to this generic transfer adapter.

Verified locally: focused Python tests and API compilation with the standard .NET
10 SDK. The API build reported dependency-version warnings. Browser validation used
synthetic checker receipts, not production bank accounts or approvals.

### Verified Domain Blockers

- The earlier [InsuranceWrapService](../../KoreNet.API/Services/InsuranceWrapService.cs)
  implementation validated coverage against a fixed amount threshold and returned
  CLAIM_PROCESSED after audit logging. Section 16 removes those unsupported success
  outcomes. Policy-backed adjudication and reimbursement remain unimplemented.
- [EscrowSettlementService](../../KoreNet.API/Services/EscrowSettlementService.cs)
  locally derives address-shaped values from an escrow identifier before using an
  orchestrator. Address format is not proof of a deployed contract or custody.
  Its returned lifecycle must be verified against authoritative orchestration and
  chain/bank evidence before being exposed as settlement success.

These are source observations, not assertions about live production state. The
domain adapters, authoritative policy/coverage data, approval-to-execution contracts,
and deployment evidence remain necessary for full-system acceptance.

## 16. Insurance Record Assessment

The saved Insurance Claim form now offers **Check insurance records**. It requires
a registered `claimId` as well as the existing coverage record (`policyId`) and
failure evidence (`failureEvidenceId`) references. This action is a read-only
record comparison, not a claim submission, coverage decision, or reimbursement.
Older saved requests without a claim ID return a validation error; their records
are not silently rewritten or associated with a guessed claim.

### Data Contract

[InsuranceEvidenceService](../../KoreNet.API/Services/InsuranceEvidenceService.cs)
reads the existing sovereign-domain tables `insurance_claims`,
`insurance_coverages`, `systemic_insurance_funds`, and `claim_documents`. The table
and column contract is grounded in
[SovereignDbContext](../../KoreNet.Sovereign.Core/Data/SovereignDbContext.cs) and
[SystemicInsuranceFund](../../KoreNet.Sovereign.Core/Domain/SystemicInsuranceFund.cs).
No tables or policy records are created by this change.

Required API configuration:

- `ConnectionStrings:InsuranceEvidence`: approved sovereign evidence database
  connection, injected through the existing secret-management path; never inline.
  Use a SELECT-only database principal, TLS, and the approved schema search path.
- `InsuranceEvidence:TenantFunds:<tenant UUID>`: explicitly reviewed fund ID for
  the tenant. There is no inferred/default fund or fallback database.

The source query is parameterized and executes in a repeatable-read, read-only
transaction. It joins claim, coverage, and fund IDs and limits the result to the
configured tenant fund. Missing records return 404; missing configuration or
unreachable evidence storage returns 503. No connection details or raw database
exceptions are returned to the browser.

Thirteen checks compare record linkage, exact claimed amount, currencies, active
flags, event/effective/expiry dates, per-entity/event/aggregate ceilings, recorded
fund availability, document linkage/hash presence, source hash presence, and claim
status. Decimal input that cannot be represented exactly is rejected rather than
rounded. Results return the original amount as text, source IDs/hashes, source
modification timestamps and an assessment timestamp.

All passing checks yield `RECORD_CHECKS_PASSED`; otherwise the result is
`RECORD_DISCREPANCIES`, with each PASS/FAIL visible. Both always return
`coverageVerified:false` and `financialExecution:false`. Claimant eligibility,
excluded events, mandatory policy conditions, aggregate utilization/reservations,
signature authenticity, vault/transaction linkage, human approval and external
reimbursement finality remain explicitly unverified. A stored PAID label is not
treated as finality evidence.

### API and CRM Wiring

`POST /api/banking/insurance/record-assessment` uses the banking BFF's existing
authenticated LICK boundary, a no-store response, audit recording and a correlated
`insurance.records.assessed` event. Infrastructure failures are published to
`korenet-infrastructure-errors`; CRM also uses its existing error/Teams path.

`POST /api/admin-forms/requests/{requestId}/insurance-assessment` requires the
original submitting operator and the stored tenant/request values. The signed
adapter rejects mismatched IDs, altered amounts/currency, missing checks, invalid
timestamps and any response claiming coverage or financial execution. A verified
response is appended as `INSURANCE_RECORDS_ASSESSED` in the CRM event timeline
before the CRM assessment event is published. Rechecking does not mutate claims,
coverage, fund balances or saved intake. Human action needs no deployment envelope.

Legacy insurance wrapper endpoints now return HTTP 409 with evidence-required
outcomes instead of claiming coverage validation, claim processing, subrogation,
or mitigation solely from audit logging. This is an intentional compatibility
change: consumers must handle the unsuccessful result and use verified domain
evidence; there is no replacement success stub.

### Verification and Limits

- 26 focused .NET insurance tests pass, including exact-decimal rejection,
  evidence conflicts, absent configuration, and legacy HTTP outcomes.
- 106 focused CRM/banking Python tests pass, including source-response integrity,
  original-operator checks and assessment audit-before-event ordering.
- API compilation succeeds. The main API test project is currently blocked by
  unrelated treasury tests referencing `ComputeRequestHash`; insurance tests were
  executed with an isolated temporary harness against the actual API assembly.
- Browser fixture checks verify form submission, failed-fund assessment display,
  and desktop/mobile rendering with synthetic data. No production data was read
  or changed. No real policy signature, DB connection, tenant-fund mapping,
  messaging delivery, claim adjudication or reimbursement has been verified.

This completes the insurance record-inspection connection, not the full insurance
engine or ecosystem release. Policy adjudication, insurer/provider integration,
approved reimbursement execution, escrow finality, and production acceptance gates
remain outstanding.