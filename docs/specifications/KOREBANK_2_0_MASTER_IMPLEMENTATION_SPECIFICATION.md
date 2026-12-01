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

## 17. Employee Online Banking Handoff (2026-09-19)

Source: owner-supplied `software_change_handoff`, schema `1.1.0`, handoff ID
`KOREBANK-EMPLOYEE-ONLINE-BANKING-20260919-001`, supplied timestamp
`2026-09-19T03:02:00-05:00`. This section supersedes conflicting personal-spending
requirements in earlier handoffs; compatible requirements remain in force.
The supplied COMPLETE/ACTIVE/VERIFIED/LIVE fields are historical assertions, not
independently verified release evidence. The requested APPROVED final state is a
target. No production certification, new deployment or transaction is attested here.

### Privacy and Activation Contract

Kore ID must establish the workforce identity and tenant. Before activation, verify
the workforce relationship, payroll enrollment, destination ownership, required
tax/payroll records and provider onboarding. Store the employee identifier,
eligibility status, verification time/source, approving system/operator and activation
receipt. An email allowlist, broad M365 role or login success is not this receipt.
Termination revokes workforce entitlements and active sessions under an approved
offboarding policy; it must not silently confiscate settled employee-owned funds.

After settlement, payroll funds belong to the employee. No routine employer review
of personal spending, manager/payroll transaction access, HR transaction retention,
or use of spending in performance, discipline, promotion or compensation decisions.
Treasury receives only aggregate funding and operational settlement information.
Keep provider-required controls, legally required sanctions controls, fraud/security,
settlement/reconciliation, returns, disputes, employee-requested support and binding
legal process. Exceptional access needs documented purpose, minimum scope and
reviewable privileged-access logs. Removing redundant employer review must not
disable issuer, processor, bank or statutory controls or maker-checker approvals.
ECB approval must never be presented as proof of a commercial-bank account.

### Architecture and Data Flow

```mermaid
flowchart LR
  Identity[Kore ID verified workforce identity] --> Portal[Employee portal]
  Identity --> Eligibility[Pre-activation eligibility and provider onboarding]
  Eligibility --> Receipt[Activation receipt]
  Portal --> BFF[Authenticated tenant and owner-scoped banking API]
  Receipt --> BFF
  BFF --> Ledger[Employee accounts and personal ledger]
  BFF --> Providers[Approved bank issuer and rail adapters]
  Payroll[Payroll operations with dual control] --> Settlement[Payroll settlement]
  Settlement --> Ledger
  Settlement --> Aggregate[Aggregate funding and reconciliation]
  Aggregate --> Treasury[Treasury operations]
  BFF --> Employee[Private statements receipts and notifications]
```

This is the target flow, not a claim that every connection exists. HR and managers
have no personal-ledger data flow. Operational audit records must minimize personal
data; notifications and Teams operational alerts must not include spending details
or sensitive push previews. Human financial actions retain application RBAC,
delegated authority, maker-checker, idempotency and audit; no AI execution gate is
added to ordinary employee actions.

### Implementation Plan and Coverage

| Phase / requirement | Inspected implementation or remaining acceptance work |
| --- | --- |
| 1: Identity and activation | Signed-in profile and module authorization exist. Kore ID workforce/tenant binding, eligibility receipts, SSO/MFA/passkeys/FIDO2 enforcement, device trust, login/session history, recovery, step-up and termination tests require integration evidence. |
| 1: Dashboard and accounts | Existing responsive portal reads accounts. Verify chequing, savings, payroll, approved currencies and goals; available versus ledger balances, timestamps, aliases, filters, deposit details, closure requests, configurable widgets and pending requests. Never total unlike currencies without disclosed conversion. |
| 1: Transactions and statements | Backend transaction and statement methods explicitly return `customer_ledger_scope_unavailable`. Implement only against a confirmed owner/tenant relationship, then PDF/CSV export, privacy, secure-download and reconciliation tests. Do not reopen global ledger reads. |
| 1: Payroll | `/payroll` currently displays service readiness, not employee pay records. Connect deposits, payslips, tax documents, history, destination/split rules, bonuses and reimbursements. Batch validation, dual control, funding, deduplication, returns/retries, reconciliation and receipts require end-to-end tests. |
| 1: Transfers | Existing submission creates a human review request, not completed settlement. Add ownership-verified own-account/employee/account-wallet transfers, beneficiary verification, fee/FX disclosure, schedules, recurring payments, tracking, receipts and supported recalls/returns. Every write needs durable principal/tenant-scoped idempotency and ambiguous-outcome recovery. |
| 2: Wallets and FX | Requested wallets: CAD, USD, EUR, GBP, ZAR, USDT. Requested fiat FX: CAD, USD, EUR, GBP, ZAR. Verify funding, payroll allocation, conversion, source/time/spread/fees, quote expiry, rate lock, liquidity, failed settlement, history, exports, recurring transfers and supported spending/freeze controls. A USDT label is not custody or on-chain evidence. |
| 3: Cards | Physical/virtual debit and separately approved credit; issuance, activation, freeze, PIN, limits, merchant/channel controls, replacement, tokens, disputes and supported travel notices. Apple Pay/Google Pay require issuer/processor/scheme/BIN/tokenization approvals. Existing card links do not attest approval. |
| 4: External rails | Wise, Interac e-Transfer, Cash App, Venmo, domestic/international wires and SWIFT require actual production agreements, geography/product approval, certification, settlement/pricing, support, test and reconciliation evidence. The current active-rail catalogue is not a certification filter; employee enablement remains incomplete. |
| Notifications and self-service | In-app/email/SMS/push preferences, quiet hours, mandatory security alerts and history. Cover payroll, transfer outcomes, cards, new payees/devices, profile changes and statements. Teams is for authorized operations only. |
| Privacy and data protection | Local tests verify own-identity reads and denial for operational-only roles. Backend tenant/ownership checks, exceptional-access logging, HR segregation, encryption, retention schedules and export/privacy tests remain required. |
| Mobile and operations | Existing portal tests are not WCAG 2.2 AA or PWA acceptance. Validate desktop/mobile and assistive technology, SLO and latency targets, degraded dependencies, tracing/metrics/synthetics, rail alerts, retry/circuit breakers, dead letters, backup/restore, DR, support and rollback. |

The next integration dependency is the authoritative Kore ID-to-tenant/account
ownership and eligibility contract, plus employee payroll/statement source APIs.
Confirm these before designing queries or adapters; `linked_by` alone must not be
assumed to establish employee account ownership. Provider endpoints and contracts
must come from approved sources, never inferred URLs or invented account references.

### API Contract

The existing read API specification is
[openapi.v2.yaml](../../services/banking-portal/openapi.v2.yaml). It includes the
authenticated `GET /api/v1/platform-handoff` readiness response and the existing
v2 profile, accounts, transactions, payment options and navigation routes.
Readiness requires the System module, returns `correlationId`, and is non-cacheable.
`equipmentReady` means configuration presence only, not successful connectivity.
Backend errors remain visible and routed through the existing incident handler.

The handoff's `/api/v1/profile`, `/accounts`, `/transactions`, `/payroll`, `/wallets`,
`/cards`, `/transfers`, `/beneficiaries`, `/fx`, `/payment-rails`, `/statements` and
`/notifications` paths are proposed contracts, not registered implementations.
Do not advertise them as available. Complete their schemas against verified
service contracts with OAuth2/OIDC, service mTLS, fine-grained ownership checks,
rate limiting, correlation IDs, structured errors, privileged audit, versioning
and deprecation policy. Writes must return stable receipts and reject conflicting
reuses of an idempotency key; retries must not duplicate posting.

### Evidence Index and Readiness Evaluation

[platform_handoff.v1.json](../../services/banking-portal/platform_handoff.v1.json)
now records the employee handoff and policy as requirements, with enforcement
explicitly `NOT_VERIFIED`. Historical release fields are preserved, not reused as
proof of this change. The evaluator additionally requires `employeePrivacy`,
`activationEligibility`, `functionalAcceptance`, `operationsSupport`,
`disasterRecovery` and `rollbackValidation`; every check needs PASS and evidence.

An operator-controlled evidence index supplies `handoff.checkEvidence[checkName]`.
Each record contains `status: PASS`, a relative artifact `reference`, hexadecimal
SHA-256 `sha256`, `reviewedBy`, `reviewedAtUtc` (UTC Z, not in the future), and
`releaseId`, `sourceCommit`, `imageDigest` matching `completionReceipt`.
Every agreement also needs an `evidence` record for each string in both its
`requiredEvidence` and `supportRequirements` lists. Missing/mismatched records,
missing files, path escapes and modified bytes cannot pass.

Set `KOREBANK_EVIDENCE_ROOT` to the protected evidence mount,
`KOREBANK_RELEASE_COMMIT` to the running release's source SHA and
`KOREBANK_RELEASE_IMAGE_DIGEST` to its immutable image digest. Keep these and
`KOREBANK_PLATFORM_HANDOFF_PATH` operator-controlled and read-only to the service.
They are not configured or deployed by this change. Hashes prove artifact integrity,
not the authenticity or adequacy of an agreement or reviewer; authorized human
review and controlled provenance of the index remain essential. Do not put secrets,
full account/card numbers, CVV or identity documents in the index or its API response.

`completionReceipt` must contain every requested field: `completedAtUtc`,
`completedBy`, `releaseId`, `sourceCommit`, `imageDigest`, `rolloutRunId`,
`environment`, `enabledFeatures`, `deferredFeatures`, `testReceiptReferences`,
`privacyBoundaryTestReference`, `securityApprovalReference`,
`providerCertificationReferences`, `evidenceRepositoryReference`,
`rollbackReference`, `finalDecision`. The environment must be production and the
decision operator-approved. No such production receipt is fabricated here.

### Verification Receipt (Local Only)

On 2026-09-22, the terminal interpreter `C:/Python313/python.exe` ran:

```text
python -m pytest services/banking-portal/tests --noconftest -q -o addopts=
280 passed
```

Tests include the bare-PASS regression (observed failing before the repair),
release/hash/path/reviewer/receipt rejection cases, positive synthetic evidence,
manager own-data isolation, payroll/treasury/administrator/compliance-only denial,
caller identity-override attempts, API correlation/no-store and JSON/YAML parsing.
All evidence fixtures are synthetic. No payment, live provider test or production
privacy certification was performed. Existing uncommitted identity-role changes
were preserved and included in the suite; these results are not an isolated commit
attestation. Browser/mobile acceptance, penetration test, SLO/DR and production
support sign-offs are not supplied by this test run.

### Release, Rollback and Final Decision

Release in the four supplied phases using feature flags and an employee pilot.
Hide external rails/card products until product/territory-specific evidence passes;
the readiness evaluator alone does not implement that feature filter. Validate
phase acceptance and required approvals before promotion; obtain the governed
rollout confirmation and record exact source, digest and rollout result. Preserve
ordinary human transaction controls throughout.

Before rollout, record the previous serving image/configuration, backward-compatible
schema strategy, backup/restore evidence and approved rollback procedure. Roll back
through the approved deployment path on privacy/authentication failures, duplicate
posting, reconciliation failure or breached release SLOs. Stop affected new
submissions, reconcile ambiguous outcomes, preserve receipts/idempotency records,
and never reverse employee ledger entries as a deployment rollback side effect.

**Final decision: NOT APPROVED for production certification.** This change delivers
evidence-based readiness evaluation, privacy regression coverage and the updated
delivery contract, not the complete employee banking implementation. UI/mobile
acceptance build, provider/network evidence, security sign-off, deployment receipt,
recovery validation and final human approval remain outstanding. No commit, image,
rollout ID or production verification is claimed for this working-tree change.

### 17.1 Enforced Privacy Boundary and Activation Gate

[employee_privacy.py](../../services/banking-portal/employee_privacy.py) enforces the
boundary server-side in `_authorize_module`, so it covers every personal surface
instead of each route separately. Personal ledger requests carrying a caller-supplied
identity parameter (`email`, `employeeId`, `koreId`, `onBehalfOf`, `impersonate`,
`tenantId` and comparable spellings) are refused with `403` and reason
`personal_ledger_identity_override`, audited to `korenet-compliance-errors` with any
operational roles held. A failed audit returns `503`; refusal is never silent.
Previously such parameters were quietly ignored, which was safe but invisible.

Identity **headers** are deliberately not refused. Ingress and service meshes inject
tenant and identity headers routinely, so refusing them would deny every request.
Headers already confer no authority and remain covered by existing tests.
This is a portal-side control; backend tenant and ownership enforcement is still
required and remains `NOT_VERIFIED`.

[employee_activation.py](../../services/banking-portal/employee_activation.py)
evaluates the six mandatory eligibility checks plus the activation receipt
(`employeeIdentifier`, `verificationSource`, `approvedBy`, `activationReceiptId`,
`verifiedAtUtc`, `status`). Evaluation is fail-closed: an absent, malformed,
mismatched, future-dated or unreachable record leaves the employee unactivated, and
`Accounts`, `Payments`, `Cards`, `Payroll` and `Vault` are withheld. `Profile`,
navigation and readiness stay reachable so an unactivated employee can see status.

Enforcement is opt-in through `KOREBANK_REQUIRE_EMPLOYEE_ACTIVATION=true`, with the
eligibility source at `KOREBANK_ACTIVATION_PATH`. It is **off by default and not
configured anywhere**, because the authoritative Kore ID eligibility source is not
wired and defaulting to enforce would deny every employee on first deploy. Enabling
it without that source denies all gated modules. Do not enable it until the source
exists and a pilot has been validated.

`INTERNAL_VERSION` is now
`2.0.0+omegafinal.master-sovereign.omega777.infinity-prime.onekore.quest`, and the
requested programme names are published as `designations` on the navigation contract
and `/health/site-capabilities`, alongside `designationsAssertCapability: false`.
These are build labels. They confer no capability, certification or readiness;
`implementationStatus` stays `PARTIAL` and readiness is decided solely by the
evidence gate in section 17.

Verification on 2026-09-22 with `C:/Python313/python.exe`:

```text
python -m pytest services/banking-portal/tests tests/test_korebank_site_capabilities.py \
  tests/runbooks/test_korebank_capability_contract.py tests/test_korebank_canonical_host.py \
  --noconftest -q -o addopts=
393 passed
```

Coverage includes override detection across query and form sources, benign parameters
(`limit`, `amount`) staying permitted, audit-failure escalation, every eligibility
check and receipt field failing closed individually, identity mismatch, future-dated
receipts, source failure, and an activated employee passing the gate and reading only
their own accounts. Statements and transaction history remain backend-blocked, and
none of this constitutes provider certification, deployment or production approval.

### 17.2 Ledger Scope Finding, New Surfaces, Continuity and Activation Approval

**The customer ledger scope was not reopened, and must not be.** The repair was
investigated against the live schema and rejected on evidence. `linked_bank_accounts`
carries only institutional and vault roles, and joining it to `settlement_transactions`
returns third-party institutional settlements, rows whose owner is the literal string
`unknown`, and duplicate postings. `settlement_transactions` holds institutional NRSO
run summaries, not employee spending. Serving those rows as an employee's own history
would breach the privacy boundary in section 17 and fabricate personal transactions.

`BankingTransactionsByEmail` and `BankingStatements` therefore still return
`customer_ledger_scope_unavailable` with `503`, `no-store` and an error published to
`korenet-infrastructure-errors`. A regression test asserts neither method touches
`settlement_transactions`, `ledger_finality` or a Fabric connection before that guard,
so the scope cannot be reopened silently. Reopening requires an employee-owned
transaction source with a verified ownership key — not a `vault_id` or `linked_by` join.

Incident diagnosis must distinguish this intentional backend `503` from alert
delivery failures. The combined `Backend and incident routing unavailable` response
retains `upstream_status` and adds `incident_routing.failed_destinations` (`Teams`
and/or `EventBus`) plus `incident_routing.teams_http_status`. A null Teams status
means no HTTP rejection status was captured; it is not a successful delivery.
Unhandled request failures expose the same routing fields without backend status.

The [incident fan-out](../../services/banking-portal/operational_fanout.py) logs
Teams delivery failures as `incident.delivery.failed` and attempts a separate,
deterministically identified audit publication to `korenet-infrastructure-errors`.
It records the HTTP status, exception type and correlation metadata, never the
webhook URL, response body or raw exception text. Both destinations remain mandatory;
failure of either still returns `503`. Audit publication failure is logged explicitly
and never recursively retried. Teams cards identify EventBus publication as `PUBLISHED`
or `FAILED`; publication does not assert consumer receipt.
These diagnostics do not repair a rejected webhook
or authorize reopening customer-ledger reads. Operators must use the captured HTTP
status to investigate the configured Teams destination through approved configuration
management, without replaying a payment to test alert delivery.

#### Investec nostro: institutional activity and customer allocations

The opt-in [Investec reader](../../services/banking-portal/investec_nostro.py)
provides two distinct read-only views:

- `/nostro` and `GET /api/v2/treasury/nostro/transactions` use the existing `Nostro`
  module grant and require explicit account-level treasury-reader membership.
  They return institutional bank activity, never an assertion that it belongs to
  an employee. An Administrator or Employee role alone does not grant access.
- With `KOREBANK_TRANSACTION_SOURCE=investec-nostro`, the dashboard, transaction
  page and `GET /api/v2/accounts/transactions` use only reviewed allocations
  belonging to the signed-in email and authenticated tenant. The default remains
  `backend`; an unknown source value fails rather than falling back.

Configure `KOREBANK_INVESTEC_PB_URL` to the approved internal `investec-pb` HTTP
service and mount an operator-reviewed JSON register read-only at
`KOREBANK_INVESTEC_NOSTRO_REGISTER`. No bank credentials or default ownership
records are added to the portal. Provisioning a real register is separate from
shipping this capability: a missing register or ownership allocation remains a
`503`, not an empty history. Production activation and deployment remain governed.

The register has integer `version: 1`, an `accounts` array and an `allocations`
array. Every record requires a non-empty `verificationReference` and a non-future,
timezone-aware `verifiedAtUtc`. These references record operator review; they are
not independently verified signatures or bank-issued ownership attestations.

| Record | Required fields |
|---|---|
| Account scope | `tenantId` (UUID), `accountId` (Investec API's opaque ID, not an inferred account number), `currency` (three-letter uppercase code), `displayName`, `treasuryReaders` (explicit email list), verification fields |
| Customer allocation | `tenantId`, `accountId`, `allocationId`, `employeeEmail`, `subledgerId`, `transactionSha256`, `bookingDate` (`YYYY-MM-DD`), positive exact-string `amount`, `currency`, reviewed customer-facing `description`, verification fields |

Use the authenticated `tid` claim or the validated M365 session's `tenant` field;
missing or conflicting tenants fail closed. No query parameter, forwarded tenant
header, institution name, vault join or description match establishes ownership.
The existing module, activation, KYC and personal-identity override checks remain
in force. The JWT middleware retains the validated tenant claim as identity metadata
without changing role grants.

The bank account must appear exactly once in the connector's account list. Its
currency must match the register using either the account-list currency or, when
that field is absent, the bank balance endpoint's currency; a configured currency
alone is not bank evidence. The transaction fingerprint is SHA-256 over UTF-8
canonical JSON of `{"accountId": account_id, "transaction": transaction}` using
sorted keys, compact separators and exact decimal strings. The institutional
view exposes that fingerprint as a **collection identifier**, not a bank-assigned
reference. A reviewer can use it to record allocations; no allocation is created
automatically. Duplicate bank rows or allocation identities are rejected rather
than guessed or deduplicated.

For each bank entry, the sum of allocations across all customers **and tenants**
sharing that account must not exceed the bank amount. Missing or changed evidence
within the requested window blocks the customer view; the institutional view does
not require successful customer allocation matching. Personal results contain only
the reviewed allocation amount and description, not the full bank amount, account
ID, institutional counterparty narrative or other customers' allocations.
`status: allocated` describes the register, not bank settlement.
`historyCoverage: reviewed-allocations-only` does not assert complete spending
history; an empty result means no registered allocations in that window.

Booking-date windows default to UTC today minus 30 days through today, inclusive,
with a maximum end-minus-start of 93 days and no future end date. Source posting
dates are retained as supplied; their date component is used for window matching,
without inferring a source time zone. Limit is 1–100, default 50. Results disclose
`availableCount` and `truncated`; UI views warn when entries are omitted by the
limit. A source response advertising another page is refused rather than falsely
reported as complete. Retrieval timestamps are generated by the reader, not
bank-issued statement timestamps. No statement PDF or bank reference is fabricated.

The [Investec connector](../../services/investec-pb/investec_client.py) preserves
decimal transaction values as strings before gateway serialization, and allocation
arithmetic uses `Decimal` without rounding. Source and mapping errors use the
existing incident fan-out. Successful reads emit a metadata-only
`banking.investec.nostro.read` audit through EventBus and Teams; an audit delivery
failure withholds the data. Neither view invokes a payment or modifies a ledger.

`ETransfer`, `Support`, `Security` and `Continuity` are now implemented and registered
in navigation, so `unimplementedModules` is empty for an employee. Scope is deliberate:

- `/etransfer` presents rail availability and **offers no send path**, because no
  e-Transfer rail is certified. It carries no form and links to the reviewed payments
  flow, so the absence of certification cannot be mistaken for a working transfer.
- `/support` shows the correlation reference and the configured channel from
  `KOREBANK_SUPPORT_CHANNEL`, and states plainly when none is configured rather than
  inventing a contact.
- `/security` reports the session and the controls actually enforced, and states that
  device trust, login history and step-up are **not available in this release**.
- `/continuity` and `GET /api/v1/continuity` are operator surfaces under the System
  module; employees receive `403`.

[continuity.py](../../services/banking-portal/continuity.py) reports declared recovery
objectives (`KOREBANK_RTO_MINUTES`, `KOREBANK_RPO_MINUTES`), critical dependency state,
and documented degraded behaviour per dependency. Disaster recovery is reported
`VALIDATED` only when the readiness gate records reviewed, release-bound
`disasterRecovery`, `rollbackValidation` and `operationsSupport` evidence, so a DR claim
and its proof cannot diverge. Declared objectives and configuration presence are
explicitly **not** a recovery test; with no evidence the posture is `NOT_VALIDATED`.

Activation was approved by the owner on 2026-09-22. Because the Kore ID eligibility
service is still not wired, approval is honoured through an operator-controlled
register at `KOREBANK_ACTIVATION_REGISTER` — a JSON file, read-only to the service,
holding a full activation receipt per employee. It takes precedence over
`KOREBANK_ACTIVATION_PATH`; an unreadable or malformed register yields no record and
never a pass. `activation_posture` reports `eligibilitySourceStatus: OPERATOR_REGISTER`
so the source of an activation is never ambiguous.

Enforcement remains off until an operator sets
`KOREBANK_REQUIRE_EMPLOYEE_ACTIVATION=true` **and** provides the register; enabling it
without one denies every gated module. The approval applies only to employees listed in
that register.

Verification on 2026-09-22 with `C:/Python313/python.exe`:

```text
python -m pytest services/banking-portal/tests --noconftest -q -o addopts=
445 passed
```

New coverage proves an approved employee is admitted to gated banking and reads only
their own accounts; approval does not activate a colleague; a `PENDING` status, blank
`approvedBy` or future-dated receipt still denies; an activated employee still cannot
select another identity; DR stays `NOT_VALIDATED` on declared objectives alone and on
every individually unpassed evidence check; and the new surfaces reject unauthorised
roles and unauthenticated access.

Still outstanding and unchanged: the employee-owned transaction and statement source,
Kore ID eligibility service, provider and card-scheme certification, penetration test,
SLO and an executed DR test, production support readiness, and final human approval.
**Production remains NOT APPROVED.**

### 17.3 KoreID Binding, Tiered Eligibility and the Generated Register

Activation receipts now require an issued `koreId`; a record without one cannot
activate. The KoreID is bound to the session, surfaced on `/security` and
`/api/v2/profile`, and carried in the activation decision, so an activation always
resolves to a specific issued identity rather than an email string alone.

**Eligibility is tiered by what each module does.** Requiring every check for every
module activated nobody, because payroll data evidences neither tax records nor
provider onboarding. Demanding provider onboarding to read your own balance would
withhold core banking for a capability balance reads never use.

| Tier | Modules | Required evidence |
| --- | --- | --- |
| Core | Accounts, Vault, Payroll | identity, employment, payroll enrolment |
| Transfer | Payments | + destination ownership |
| Issued | Cards | + tax and payroll records, provider onboarding |

An unknown gated module demands the full set, so a new module fails closed.

[generate_korebank_activation_register.py](../../Scripts/generate_korebank_activation_register.py)
derives the register from `korenet_crm.public.crm_payroll_employees` inside a
`SET TRANSACTION READ ONLY` transaction, joined to ACTIVE issued KoreIDs from the
allocation list. Each check records the row and column it was derived from. Checks the
data cannot evidence are marked `NOT_EVIDENCED` and are never inferred or defaulted.
Destination ownership requires a recorded beneficial holder, not merely an account
number, because a recorded account number is not verified ownership.

Measured against live payroll on 2026-09-22 (236 portal-domain employees):

| Outcome | Count |
| --- | --- |
| Activated into the register | 156 |
| Skipped — no ACTIVE KoreID | 69 |
| Skipped — duplicate payroll identity | 11 |
| Activated for Accounts / Vault / Payroll | 156 |
| Activated for Payments | 30 |
| Activated for Cards | 0 |

Two data findings arise from this and are **not** fixed here. First,
`crm_payroll_employees.kore_id` is populated for **0 of 305** rows, so KoreID is not
wired into CRM payroll; the register resolves identity from the allocation list
instead. Backfilling that column is a production payroll write and must go through a
governed runbook. Second, **11 employees share a payroll email with another row**;
duplicates are refused rather than silently collapsed, because two payroll rows for one
address cannot establish whose money it is. Both need owner action.

**Enforcement is enabled in the manifest and is not yet deployed.**
`KOREBANK_REQUIRE_EMPLOYEE_ACTIVATION=true` ships together with a read-only mount of
the `korebank-activation-register` secret, and a test asserts enforcement can never
ship without its register mounted. The register is written under `artifacts/`, which
`.gitignore` excludes, so 156 employee identities are not committed to the repository.

Before any rollout the operator must create the secret from the generated register:

```bash
kubectl -n default create secret generic korebank-activation-register \
  --from-file=activation-register.json=artifacts/korebank/activation-register.json
```

Deploying enforcement without that secret denies every gated module to every employee.
**On rollout, 69 employees who can sign in today lose Accounts, Payroll and Vault**
until a KoreID is issued to them, and 126 of the 156 activated employees will not have
Payments until a beneficial holder is recorded against their destination account. Those
are consequences of the evidence, not defects in the gate.

Verification on 2026-09-22 with `C:/Python313/python.exe`:

```text
python -m pytest services/banking-portal/tests --noconftest -q -o addopts=
467 passed
```

Coverage proves the generator passes only what a row evidences, never passes provider
onboarding from payroll data, refuses employees without an issued KoreID, refuses
duplicate payroll identities, and produces a record that activates core banking and
Payments but not Cards. The query is asserted read-only and scoped to the portal
domain. The real generated register was smoke-tested through the portal's own
activation logic: 156 core, 30 Payments, 0 Cards, unknown email rejected, and one
employee's record refused for another identity.

### 17.4 CRM KoreID Backfill Runbook (Authored, Not Registered)

[RB-CRM-PAYROLL-KOREID-BACKFILL-001](../../config/runbooks/RB-CRM-PAYROLL-KOREID-BACKFILL-001.yaml)
and [its script](../../Scripts/rb_crm_payroll_koreid_backfill_001.py) close the first
data finding in section 17.3: `crm_payroll_employees.kore_id` is empty on all 305 rows,
so payroll carries no link to the 294 issued identities.

The runbook copies an already-issued KoreID onto the payroll row for that exact email.
It **never mints an identity** — issuance is a separate governed act, and an employee
with no ACTIVE allocation record keeps an empty `kore_id` and is reported. Matching is
by email only; name matching was rejected because names are not unique in the roster and
a near-match would attach one employee's sovereign identity to another's salary record.
Only `kore_id` and `updated_at` are written; salary, account, status and screening are
untouched, and a test asserts no payroll or screening field appears in the update.

The allocation export is **not committed** — `.gitignore` excludes `*-allocation-list.csv`
because it carries 294 identities — so the operator supplies it at execution time and the
approval pins its `mappingSha256`. A changed, absent or unreadable export refuses, as does
a duplicate mapping, a moved eligible count, an email appearing on more than one payroll
row, or any written value that is not the mapped identity. Execution is atomic,
dry-run by default and idempotent.

`registrationStatus` is `PENDING_OWNER_REGISTRATION`: no dispatcher is bound in the
runbook executor, and a test asserts the identifier does not appear there. **Authoring a
runbook must not make it executable** — registration is what confers execution, so it
stays an owner decision. Until it is registered the runbook cannot run.

Issuing KoreIDs to the 69 employees who have none was **not performed**. That mints
sovereign identities in production and was not separately approved.

Verification on 2026-09-22 with `C:/Python313/python.exe`:

```text
python -m pytest services/banking-portal/tests \
  tests/scripts/test_rb_crm_payroll_koreid_backfill_001.py \
  tests/test_korebank_site_capabilities.py \
  tests/runbooks/test_korebank_capability_contract.py \
  tests/test_korebank_canonical_host.py --noconftest -q -o addopts=
507 passed
```
