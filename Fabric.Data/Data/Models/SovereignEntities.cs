using System.Security.Cryptography;

// ── Sovereign module entities (migrated from KoreNet.Sovereign.Core Domain + Enums) ──
// Tables live in the "sovereign" schema via SovereignConfigurations.cs.
// Entities sit in a dedicated sub-namespace so the ~100 generic domain names
// (Dispute, License, Standard, Budget, SettlementInstruction, ...) cannot collide
// with other Fabric.Data.Data.Models types.
namespace Fabric.Data.Data.Models.Sovereign;


// ═══ Enums/SovereignEnums.cs ═══


/// <summary>
/// Chamber type in the Sovereign DAO Cooperative.
/// LOCKED - DO NOT MODIFY VALUES. Constitutional governance structure.
/// </summary>
public enum ChamberType
{
    /// <summary>Kingdom chamber - sovereign nation states</summary>
    KINGDOM = 0,
    
    /// <summary>Country chamber - member countries</summary>
    COUNTRY = 1
}

/// <summary>
/// Governance action type for constitutional governance.
/// LOCKED - DO NOT MODIFY VALUES.
/// </summary>
public enum GovernanceActionType
{
    /// <summary>Constitutional amendment proposal</summary>
    CONSTITUTIONAL_AMENDMENT = 0,
    
    /// <summary>Treasury ceiling adjustment</summary>
    TREASURY_CEILING = 1,
    
    /// <summary>Emergency framework activation</summary>
    EMERGENCY_FRAMEWORK = 2,
    
    /// <summary>Oversight appointment</summary>
    OVERSIGHT_APPOINTMENT = 3,
    
    /// <summary>Reserve allocation change</summary>
    RESERVE_ALLOCATION = 4,
    
    /// <summary>Regulatory rule change</summary>
    REGULATORY_RULE = 5,
    
    /// <summary>Systemic insurance fund adjustment</summary>
    INSURANCE_FUND_ADJUSTMENT = 6,
    
    /// <summary>Central bank policy change</summary>
    MONETARY_POLICY = 7,
    
    /// <summary>Licensing authority delegation</summary>
    LICENSING_DELEGATION = 8,
    
    /// <summary>Arbitration court ruling enforcement</summary>
    ARBITRATION_ENFORCEMENT = 9
}

/// <summary>
/// Governance proposal status.
/// LOCKED - DO NOT MODIFY VALUES.
/// </summary>
public enum ProposalStatus
{
    /// <summary>Proposal drafted but not submitted</summary>
    DRAFT = 0,
    
    /// <summary>Proposal submitted for review</summary>
    SUBMITTED = 1,
    
    /// <summary>Proposal under deliberation</summary>
    DELIBERATION = 2,
    
    /// <summary>Proposal in voting phase</summary>
    VOTING = 3,
    
    /// <summary>Proposal approved by required chambers</summary>
    APPROVED = 4,
    
    /// <summary>Proposal rejected</summary>
    REJECTED = 5,
    
    /// <summary>Proposal vetoed by oversight</summary>
    VETOED = 6,
    
    /// <summary>Proposal enacted into law</summary>
    ENACTED = 7,
    
    /// <summary>Proposal expired without action</summary>
    EXPIRED = 8,
    
    /// <summary>Proposal withdrawn by sponsor</summary>
    WITHDRAWN = 9
}

/// <summary>
/// Central bank license type.
/// LOCKED - DO NOT MODIFY VALUES.
/// </summary>
public enum LicenseType
{
    /// <summary>Full banking license</summary>
    FULL_BANKING = 0,
    
    /// <summary>Restricted banking license</summary>
    RESTRICTED_BANKING = 1,
    
    /// <summary>Payment institution license</summary>
    PAYMENT_INSTITUTION = 2,
    
    /// <summary>Electronic money institution license</summary>
    E_MONEY_INSTITUTION = 3,
    
    /// <summary>Investment firm license</summary>
    INVESTMENT_FIRM = 4,
    
    /// <summary>Insurance company license</summary>
    INSURANCE_COMPANY = 5,
    
    /// <summary>Asset management license</summary>
    ASSET_MANAGEMENT = 6,
    
    /// <summary>Crypto asset service provider license</summary>
    CRYPTO_ASSET_PROVIDER = 7,
    
    /// <summary>Central counterparty license</summary>
    CENTRAL_COUNTERPARTY = 8,
    
    /// <summary>Trade repository license</summary>
    TRADE_REPOSITORY = 9
}

/// <summary>
/// License status.
/// LOCKED - DO NOT MODIFY VALUES.
/// </summary>
public enum LicenseStatus
{
    /// <summary>License application pending</summary>
    PENDING = 0,
    
    /// <summary>License granted and active</summary>
    ACTIVE = 1,
    
    /// <summary>License suspended</summary>
    SUSPENDED = 2,
    
    /// <summary>License revoked</summary>
    REVOKED = 3,
    
    /// <summary>License expired</summary>
    EXPIRED = 4,
    
    /// <summary>License under review</summary>
    UNDER_REVIEW = 5,
    
    /// <summary>License conditionally approved</summary>
    CONDITIONAL = 6,
    
    /// <summary>License application rejected</summary>
    REJECTED = 7
}

/// <summary>
/// Supervisory action type.
/// LOCKED - DO NOT MODIFY VALUES.
/// </summary>
public enum SupervisoryActionType
{
    /// <summary>Routine examination</summary>
    ROUTINE_EXAMINATION = 0,
    
    /// <summary>Targeted examination</summary>
    TARGETED_EXAMINATION = 1,
    
    /// <summary>Capital adequacy review</summary>
    CAPITAL_REVIEW = 2,
    
    /// <summary>Liquidity review</summary>
    LIQUIDITY_REVIEW = 3,
    
    /// <summary>Governance review</summary>
    GOVERNANCE_REVIEW = 4,
    
    /// <summary>AML/CFT inspection</summary>
    AML_CFT_INSPECTION = 5,
    
    /// <summary>Formal warning issued</summary>
    FORMAL_WARNING = 6,
    
    /// <summary>Corrective action required</summary>
    CORRECTIVE_ACTION = 7,
    
    /// <summary>Enforcement action</summary>
    ENFORCEMENT_ACTION = 8,
    
    /// <summary>Resolution proceeding</summary>
    RESOLUTION_PROCEEDING = 9
}

/// <summary>
/// Resolution authority action type.
/// LOCKED - DO NOT MODIFY VALUES.
/// </summary>
public enum ResolutionActionType
{
    /// <summary>Early intervention</summary>
    EARLY_INTERVENTION = 0,
    
    /// <summary>Recovery plan activation</summary>
    RECOVERY_PLAN = 1,
    
    /// <summary>Resolution plan activation</summary>
    RESOLUTION_PLAN = 2,
    
    /// <summary>Bail-in of liabilities</summary>
    BAIL_IN = 3,
    
    /// <summary>Sale of business</summary>
    SALE_OF_BUSINESS = 4,
    
    /// <summary>Bridge institution</summary>
    BRIDGE_INSTITUTION = 5,
    
    /// <summary>Asset separation</summary>
    ASSET_SEPARATION = 6,
    
    /// <summary>Orderly wind-down</summary>
    ORDERLY_WIND_DOWN = 7,
    
    /// <summary>Government stabilization</summary>
    GOVERNMENT_STABILIZATION = 8,
    
    /// <summary>Liquidation</summary>
    LIQUIDATION = 9
}

/// <summary>
/// Treasury budget category.
/// LOCKED - DO NOT MODIFY VALUES.
/// </summary>
public enum BudgetCategory
{
    /// <summary>Operational expenses</summary>
    OPERATIONAL = 0,
    
    /// <summary>Capital expenditure</summary>
    CAPITAL = 1,
    
    /// <summary>Reserve allocation</summary>
    RESERVE = 2,
    
    /// <summary>Guarantee provision</summary>
    GUARANTEE = 3,
    
    /// <summary>Insurance fund contribution</summary>
    INSURANCE_FUND = 4,
    
    /// <summary>Emergency fund</summary>
    EMERGENCY_FUND = 5,
    
    /// <summary>Development fund</summary>
    DEVELOPMENT_FUND = 6,
    
    /// <summary>Debt service</summary>
    DEBT_SERVICE = 7,
    
    /// <summary>Transfer to other entities</summary>
    TRANSFER = 8,
    
    /// <summary>Contingency reserve</summary>
    CONTINGENCY = 9
}

/// <summary>
/// Guarantee type for sovereign guarantees.
/// LOCKED - DO NOT MODIFY VALUES.
/// </summary>
public enum GuaranteeType
{
    /// <summary>Full guarantee - 100% coverage</summary>
    FULL = 0,
    
    /// <summary>Partial guarantee - limited coverage</summary>
    PARTIAL = 1,
    
    /// <summary>First-loss guarantee</summary>
    FIRST_LOSS = 2,
    
    /// <summary>Pari-passu guarantee</summary>
    PARI_PASSU = 3,
    
    /// <summary>Subordinated guarantee</summary>
    SUBORDINATED = 4,
    
    /// <summary>Counter-guarantee</summary>
    COUNTER_GUARANTEE = 5,
    
    /// <summary>Performance guarantee</summary>
    PERFORMANCE = 6,
    
    /// <summary>Payment guarantee</summary>
    PAYMENT = 7,
    
    /// <summary>Liquidity guarantee</summary>
    LIQUIDITY = 8,
    
    /// <summary>Credit enhancement</summary>
    CREDIT_ENHANCEMENT = 9
}

/// <summary>
/// Reserve asset type for Commonwealth Sovereign Reserve.
/// LOCKED - DO NOT MODIFY VALUES.
/// </summary>
public enum ReserveAssetType
{
    /// <summary>Gold bullion</summary>
    GOLD = 0,
    
    /// <summary>Foreign currency reserves</summary>
    FOREIGN_CURRENCY = 1,
    
    /// <summary>Government securities</summary>
    GOVERNMENT_SECURITIES = 2,
    
    /// <summary>Special Drawing Rights (SDR)</summary>
    SDR = 3,
    
    /// <summary>IMF reserve position</summary>
    IMF_RESERVE = 4,
    
    /// <summary>Cryptocurrency reserves</summary>
    CRYPTOCURRENCY = 5,
    
    /// <summary>Commodity reserves</summary>
    COMMODITY = 6,
    
    /// <summary>Real estate holdings</summary>
    REAL_ESTATE = 7,
    
    /// <summary>Infrastructure assets</summary>
    INFRASTRUCTURE = 8,
    
    /// <summary>Strategic reserves</summary>
    STRATEGIC = 9
}

/// <summary>
/// Proof of reserves verification status.
/// LOCKED - DO NOT MODIFY VALUES.
/// </summary>
public enum ProofOfReservesStatus
{
    /// <summary>Verification pending</summary>
    PENDING = 0,
    
    /// <summary>Verification in progress</summary>
    IN_PROGRESS = 1,
    
    /// <summary>Fully verified</summary>
    VERIFIED = 2,
    
    /// <summary>Partially verified</summary>
    PARTIAL = 3,
    
    /// <summary>Verification failed</summary>
    FAILED = 4,
    
    /// <summary>Discrepancy detected</summary>
    DISCREPANCY = 5,
    
    /// <summary>Under investigation</summary>
    UNDER_INVESTIGATION = 6,
    
    /// <summary>Verification expired</summary>
    EXPIRED = 7
}

/// <summary>
/// Title type for Custodial Trust registry.
/// LOCKED - DO NOT MODIFY VALUES.
/// </summary>
public enum TitleType
{
    /// <summary>Legal ownership title</summary>
    LEGAL_OWNERSHIP = 0,
    
    /// <summary>Beneficial ownership</summary>
    BENEFICIAL_OWNERSHIP = 1,
    
    /// <summary>Security interest</summary>
    SECURITY_INTEREST = 2,
    
    /// <summary>Pledge</summary>
    PLEDGE = 3,
    
    /// <summary>Lien</summary>
    LIEN = 4,
    
    /// <summary>Trust interest</summary>
    TRUST_INTEREST = 5,
    
    /// <summary>Custodial holding</summary>
    CUSTODIAL = 6,
    
    /// <summary>Nominee holding</summary>
    NOMINEE = 7,
    
    /// <summary>Joint ownership</summary>
    JOINT = 8,
    
    /// <summary>Encumbered ownership</summary>
    ENCUMBERED = 9
}

/// <summary>
/// Rehypothecation status for non-rehypothecation controls.
/// LOCKED - DO NOT MODIFY VALUES.
/// </summary>
public enum RehypothecationStatus
{
    /// <summary>Rehypothecation prohibited</summary>
    PROHIBITED = 0,
    
    /// <summary>Rehypothecation allowed with consent</summary>
    ALLOWED_WITH_CONSENT = 1,
    
    /// <summary>Rehypothecation allowed up to limit</summary>
    LIMITED = 2,
    
    /// <summary>Rehypothecation unrestricted</summary>
    UNRESTRICTED = 3,
    
    /// <summary>Asset currently rehypothecated</summary>
    REHYPOTHECATED = 4,
    
    /// <summary>Rehypothecation chain detected</summary>
    CHAIN_DETECTED = 5
}

/// <summary>
/// Audit type for Independent Audit Authority.
/// LOCKED - DO NOT MODIFY VALUES.
/// </summary>
public enum AuditType
{
    /// <summary>Financial audit</summary>
    FINANCIAL = 0,
    
    /// <summary>Compliance audit</summary>
    COMPLIANCE = 1,
    
    /// <summary>Operational audit</summary>
    OPERATIONAL = 2,
    
    /// <summary>IT/Systems audit</summary>
    IT_SYSTEMS = 3,
    
    /// <summary>Forensic audit</summary>
    FORENSIC = 4,
    
    /// <summary>Governance audit</summary>
    GOVERNANCE = 5,
    
    /// <summary>Performance audit</summary>
    PERFORMANCE = 6,
    
    /// <summary>Special investigation</summary>
    SPECIAL_INVESTIGATION = 7,
    
    /// <summary>Continuous audit</summary>
    CONTINUOUS = 8,
    
    /// <summary>Integrated audit</summary>
    INTEGRATED = 9
}

/// <summary>
/// Audit report classification for court admissibility.
/// LOCKED - DO NOT MODIFY VALUES.
/// </summary>
public enum AuditReportClassification
{
    /// <summary>Public report - unrestricted</summary>
    PUBLIC = 0,
    
    /// <summary>Restricted - limited distribution</summary>
    RESTRICTED = 1,
    
    /// <summary>Confidential - need to know</summary>
    CONFIDENTIAL = 2,
    
    /// <summary>Secret - highly restricted</summary>
    SECRET = 3,
    
    /// <summary>Court sealed - legal proceedings only</summary>
    COURT_SEALED = 4,
    
    /// <summary>Regulatory only - regulators only</summary>
    REGULATORY_ONLY = 5
}

/// <summary>
/// Standard type for Standards & Certification Authority.
/// LOCKED - DO NOT MODIFY VALUES.
/// </summary>
public enum StandardType
{
    /// <summary>Technical standard</summary>
    TECHNICAL = 0,
    
    /// <summary>Operational standard</summary>
    OPERATIONAL = 1,
    
    /// <summary>Security standard</summary>
    SECURITY = 2,
    
    /// <summary>Compliance standard</summary>
    COMPLIANCE = 3,
    
    /// <summary>Interoperability standard</summary>
    INTEROPERABILITY = 4,
    
    /// <summary>Data standard</summary>
    DATA = 5,
    
    /// <summary>Reporting standard</summary>
    REPORTING = 6,
    
    /// <summary>Governance standard</summary>
    GOVERNANCE = 7,
    
    /// <summary>Risk management standard</summary>
    RISK_MANAGEMENT = 8,
    
    /// <summary>Environmental standard</summary>
    ENVIRONMENTAL = 9
}

/// <summary>
/// Certification status.
/// LOCKED - DO NOT MODIFY VALUES.
/// </summary>
public enum CertificationStatus
{
    /// <summary>Certification pending</summary>
    PENDING = 0,
    
    /// <summary>Certification in progress</summary>
    IN_PROGRESS = 1,
    
    /// <summary>Certified</summary>
    CERTIFIED = 2,
    
    /// <summary>Conditionally certified</summary>
    CONDITIONAL = 3,
    
    /// <summary>Certification denied</summary>
    DENIED = 4,
    
    /// <summary>Certification suspended</summary>
    SUSPENDED = 5,
    
    /// <summary>Certification revoked</summary>
    REVOKED = 6,
    
    /// <summary>Certification expired</summary>
    EXPIRED = 7,
    
    /// <summary>Recertification required</summary>
    RECERTIFICATION_REQUIRED = 8
}

/// <summary>
/// Dispute type for Financial Arbitration Court.
/// LOCKED - DO NOT MODIFY VALUES.
/// </summary>
public enum DisputeType
{
    /// <summary>Contract dispute</summary>
    CONTRACT = 0,
    
    /// <summary>Settlement dispute</summary>
    SETTLEMENT = 1,
    
    /// <summary>Custody dispute</summary>
    CUSTODY = 2,
    
    /// <summary>Regulatory dispute</summary>
    REGULATORY = 3,
    
    /// <summary>Licensing dispute</summary>
    LICENSING = 4,
    
    /// <summary>Insurance claim dispute</summary>
    INSURANCE_CLAIM = 5,
    
    /// <summary>Title dispute</summary>
    TITLE = 6,
    
    /// <summary>Governance dispute</summary>
    GOVERNANCE = 7,
    
    /// <summary>Cross-border dispute</summary>
    CROSS_BORDER = 8,
    
    /// <summary>Constitutional dispute</summary>
    CONSTITUTIONAL = 9
}

/// <summary>
/// Dispute status.
/// LOCKED - DO NOT MODIFY VALUES.
/// </summary>
public enum DisputeStatus
{
    /// <summary>Dispute filed</summary>
    FILED = 0,
    
    /// <summary>Dispute acknowledged</summary>
    ACKNOWLEDGED = 1,
    
    /// <summary>Under mediation</summary>
    MEDIATION = 2,
    
    /// <summary>Under arbitration</summary>
    ARBITRATION = 3,
    
    /// <summary>Hearing scheduled</summary>
    HEARING_SCHEDULED = 4,
    
    /// <summary>Hearing in progress</summary>
    HEARING_IN_PROGRESS = 5,
    
    /// <summary>Awaiting ruling</summary>
    AWAITING_RULING = 6,
    
    /// <summary>Ruling issued</summary>
    RULING_ISSUED = 7,
    
    /// <summary>Under appeal</summary>
    UNDER_APPEAL = 8,
    
    /// <summary>Ruling enforced</summary>
    ENFORCED = 9,
    
    /// <summary>Dispute settled</summary>
    SETTLED = 10,
    
    /// <summary>Dispute dismissed</summary>
    DISMISSED = 11
}

/// <summary>
/// Insurance coverage type for Systemic Insurance Fund.
/// LOCKED - DO NOT MODIFY VALUES.
/// </summary>
public enum InsuranceCoverageType
{
    /// <summary>Deposit insurance</summary>
    DEPOSIT = 0,
    
    /// <summary>Investment protection</summary>
    INVESTMENT = 1,
    
    /// <summary>Settlement guarantee</summary>
    SETTLEMENT = 2,
    
    /// <summary>Counterparty default</summary>
    COUNTERPARTY_DEFAULT = 3,
    
    /// <summary>Operational risk</summary>
    OPERATIONAL_RISK = 4,
    
    /// <summary>Cyber risk</summary>
    CYBER_RISK = 5,
    
    /// <summary>Systemic risk</summary>
    SYSTEMIC_RISK = 6,
    
    /// <summary>Liquidity support</summary>
    LIQUIDITY_SUPPORT = 7,
    
    /// <summary>Resolution funding</summary>
    RESOLUTION_FUNDING = 8,
    
    /// <summary>Catastrophic loss</summary>
    CATASTROPHIC = 9
}

/// <summary>
/// Default waterfall tier for insurance payouts.
/// LOCKED - DO NOT MODIFY VALUES.
/// </summary>
public enum WaterfallTier
{
    /// <summary>Tier 1 - Equity absorption</summary>
    EQUITY = 0,
    
    /// <summary>Tier 2 - Subordinated debt</summary>
    SUBORDINATED_DEBT = 1,
    
    /// <summary>Tier 3 - Senior unsecured</summary>
    SENIOR_UNSECURED = 2,
    
    /// <summary>Tier 4 - Covered deposits excess</summary>
    COVERED_DEPOSITS_EXCESS = 3,
    
    /// <summary>Tier 5 - Insurance fund</summary>
    INSURANCE_FUND = 4,
    
    /// <summary>Tier 6 - Resolution fund</summary>
    RESOLUTION_FUND = 5,
    
    /// <summary>Tier 7 - Government backstop</summary>
    GOVERNMENT_BACKSTOP = 6,
    
    /// <summary>Tier 8 - Sovereign guarantee</summary>
    SOVEREIGN_GUARANTEE = 7
}

/// <summary>
/// Constitutional invariant type.
/// LOCKED - DO NOT MODIFY VALUES. These are fundamental system constraints.
/// </summary>
public enum ConstitutionalInvariant
{
    /// <summary>Recognition is not settlement - must be separate</summary>
    RECOGNITION_NOT_SETTLEMENT = 0,
    
    /// <summary>No settlement without legal finality</summary>
    NO_SETTLEMENT_WITHOUT_FINALITY = 1,
    
    /// <summary>Dual control required everywhere</summary>
    DUAL_CONTROL_REQUIRED = 2,
    
    /// <summary>Treasury cannot compel monetary issuance</summary>
    TREASURY_CANNOT_COMPEL_ISSUANCE = 3,
    
    /// <summary>Audit authority cannot be overridden</summary>
    AUDIT_AUTHORITY_INVIOLABLE = 4,
    
    /// <summary>Public repository is immutable</summary>
    PUBLIC_REPOSITORY_IMMUTABLE = 5,
    
    /// <summary>Separation of powers must be maintained</summary>
    SEPARATION_OF_POWERS = 6,
    
    /// <summary>No retroactive law changes</summary>
    NO_RETROACTIVE_CHANGES = 7,
    
    /// <summary>Due process required for all actions</summary>
    DUE_PROCESS_REQUIRED = 8,
    
    /// <summary>Evidence chain must be unbroken</summary>
    EVIDENCE_CHAIN_UNBROKEN = 9
}

/// <summary>
/// Constitutional event type - failure modes are constitutional events.
/// LOCKED - DO NOT MODIFY VALUES.
/// </summary>
public enum ConstitutionalEventType
{
    /// <summary>Invariant violation detected</summary>
    INVARIANT_VIOLATION = 0,
    
    /// <summary>Separation of powers breach</summary>
    SEPARATION_BREACH = 1,
    
    /// <summary>Dual control bypass attempt</summary>
    DUAL_CONTROL_BYPASS = 2,
    
    /// <summary>Audit authority override attempt</summary>
    AUDIT_OVERRIDE_ATTEMPT = 3,
    
    /// <summary>Repository tampering detected</summary>
    REPOSITORY_TAMPERING = 4,
    
    /// <summary>Settlement without finality attempt</summary>
    SETTLEMENT_WITHOUT_FINALITY = 5,
    
    /// <summary>Treasury overreach detected</summary>
    TREASURY_OVERREACH = 6,
    
    /// <summary>Evidence chain break</summary>
    EVIDENCE_CHAIN_BREAK = 7,
    
    /// <summary>Constitutional crisis declared</summary>
    CONSTITUTIONAL_CRISIS = 8,
    
    /// <summary>Emergency powers invoked</summary>
    EMERGENCY_POWERS = 9
}

/// <summary>
/// People's Bank Network member type.
/// LOCKED - DO NOT MODIFY VALUES.
/// </summary>
public enum PeoplesBankMemberType
{
    /// <summary>Full member bank</summary>
    FULL_MEMBER = 0,
    
    /// <summary>Associate member</summary>
    ASSOCIATE = 1,
    
    /// <summary>Correspondent bank</summary>
    CORRESPONDENT = 2,
    
    /// <summary>Agent bank</summary>
    AGENT = 3,
    
    /// <summary>Clearing member</summary>
    CLEARING_MEMBER = 4,
    
    /// <summary>Settlement member</summary>
    SETTLEMENT_MEMBER = 5,
    
    /// <summary>Observer status</summary>
    OBSERVER = 6,
    
    /// <summary>Suspended member</summary>
    SUSPENDED = 7
}

/// <summary>
/// Constitutional invariant type for enforcement service.
/// LOCKED - DO NOT MODIFY VALUES.
/// </summary>
public enum ConstitutionalInvariantType
{
    /// <summary>Recognition is not settlement</summary>
    RecognitionNotSettlement = 0,
    
    /// <summary>No settlement without legal finality</summary>
    NoSettlementWithoutFinality = 1,
    
    /// <summary>Dual control required everywhere</summary>
    DualControlEverywhere = 2,
    
    /// <summary>Treasury cannot compel monetary issuance</summary>
    TreasuryCannotCompelIssuance = 3,
    
    /// <summary>Audit authority cannot be overridden</summary>
    AuditAuthorityInviolable = 4,
    
    /// <summary>Public repository is immutable</summary>
    PublicRepositoryImmutable = 5
}

/// <summary>
/// Constitutional event severity level.
/// LOCKED - DO NOT MODIFY VALUES.
/// </summary>
public enum ConstitutionalEventSeverity
{
    /// <summary>Informational event</summary>
    Info = 0,
    
    /// <summary>Low severity</summary>
    Low = 1,
    
    /// <summary>Medium severity</summary>
    Medium = 2,
    
    /// <summary>High severity</summary>
    High = 3,
    
    /// <summary>Critical severity - requires immediate action</summary>
    Critical = 4
}

/// <summary>
/// Vote type for governance proposals.
/// LOCKED - DO NOT MODIFY VALUES.
/// </summary>
public enum VoteType
{
    /// <summary>Vote in favor</summary>
    For = 0,
    
    /// <summary>Vote against</summary>
    Against = 1,
    
    /// <summary>Abstain from voting</summary>
    Abstain = 2
}

/// <summary>
/// Backstop drawdown status.
/// LOCKED - DO NOT MODIFY VALUES.
/// </summary>
public enum BackstopDrawdownStatus
{
    /// <summary>Drawdown requested</summary>
    Requested = 0,
    
    /// <summary>Drawdown approved</summary>
    Approved = 1,
    
    /// <summary>Drawdown disbursed</summary>
    Disbursed = 2,
    
    /// <summary>Drawdown repaid</summary>
    Repaid = 3,
    
    /// <summary>Drawdown rejected</summary>
    Rejected = 4
}

/// <summary>
/// Reserve rebalancing status.
/// LOCKED - DO NOT MODIFY VALUES.
/// </summary>
public enum RebalancingStatus
{
    /// <summary>Rebalancing initiated</summary>
    Initiated = 0,
    
    /// <summary>Rebalancing approved</summary>
    Approved = 1,
    
    /// <summary>Rebalancing executed</summary>
    Executed = 2,
    
    /// <summary>Rebalancing cancelled</summary>
    Cancelled = 3
}

/// <summary>
/// Vault attestation status.
/// LOCKED - DO NOT MODIFY VALUES.
/// </summary>
public enum AttestationStatus
{
    /// <summary>Attestation in progress</summary>
    InProgress = 0,
    
    /// <summary>Attestation verified</summary>
    Verified = 1,
    
    /// <summary>Discrepancies found</summary>
    DiscrepanciesFound = 2,
    
    /// <summary>Attestation failed</summary>
    Failed = 3
}

/// <summary>
/// Rehypothecation event type.
/// LOCKED - DO NOT MODIFY VALUES.
/// </summary>
public enum RehypothecationEventType
{
    /// <summary>Asset rehypothecated</summary>
    Rehypothecated = 0,
    
    /// <summary>Asset returned</summary>
    Returned = 1,
    
    /// <summary>Consent granted</summary>
    ConsentGranted = 2,
    
    /// <summary>Consent revoked</summary>
    ConsentRevoked = 3
}

/// <summary>
/// Audit engagement status.
/// LOCKED - DO NOT MODIFY VALUES.
/// </summary>
public enum AuditEngagementStatus
{
    /// <summary>Planning phase</summary>
    Planning = 0,
    
    /// <summary>Fieldwork phase</summary>
    Fieldwork = 1,
    
    /// <summary>Reporting phase</summary>
    Reporting = 2,
    
    /// <summary>Completed</summary>
    Completed = 3,
    
    /// <summary>Cancelled</summary>
    Cancelled = 4
}

/// <summary>
/// Forensic investigation status.
/// LOCKED - DO NOT MODIFY VALUES.
/// </summary>
public enum ForensicInvestigationStatus
{
    /// <summary>Investigation active</summary>
    Active = 0,
    
    /// <summary>Investigation completed</summary>
    Completed = 1,
    
    /// <summary>Investigation suspended</summary>
    Suspended = 2,
    
    /// <summary>Referred to law enforcement</summary>
    ReferredToLawEnforcement = 3
}

/// <summary>
/// Governance audit status.
/// LOCKED - DO NOT MODIFY VALUES.
/// </summary>
public enum GovernanceAuditStatus
{
    /// <summary>Audit in progress</summary>
    InProgress = 0,
    
    /// <summary>Audit completed</summary>
    Completed = 1,
    
    /// <summary>Audit cancelled</summary>
    Cancelled = 2
}

/// <summary>
/// Member bank status for People's Bank Network.
/// LOCKED - DO NOT MODIFY VALUES.
/// </summary>
public enum MemberBankStatus
{
    /// <summary>Bank registration pending</summary>
    PENDING = 0,
    
    /// <summary>Bank active in network</summary>
    ACTIVE = 1,
    
    /// <summary>Bank suspended</summary>
    SUSPENDED = 2,
    
    /// <summary>Bank terminated</summary>
    TERMINATED = 3
}

/// <summary>
/// Service subscription status.
/// LOCKED - DO NOT MODIFY VALUES.
/// </summary>
public enum SubscriptionStatus
{
    /// <summary>Subscription active</summary>
    ACTIVE = 0,
    
    /// <summary>Subscription cancelled</summary>
    CANCELLED = 1,
    
    /// <summary>Subscription suspended</summary>
    SUSPENDED = 2,
    
    /// <summary>Subscription expired</summary>
    EXPIRED = 3
}

/// <summary>
/// Settlement status for network settlements.
/// LOCKED - DO NOT MODIFY VALUES.
/// </summary>
public enum SettlementStatus
{
    /// <summary>Settlement initiated</summary>
    INITIATED = 0,
    
    /// <summary>Settlement processing</summary>
    PROCESSING = 1,
    
    /// <summary>Settlement completed</summary>
    COMPLETED = 2,
    
    /// <summary>Settlement failed</summary>
    FAILED = 3
}

/// <summary>
/// Insurance claim status.
/// LOCKED - DO NOT MODIFY VALUES.
/// </summary>
public enum ClaimStatus
{
    /// <summary>Claim filed</summary>
    FILED = 0,
    
    /// <summary>Claim under review</summary>
    UNDER_REVIEW = 1,
    
    /// <summary>Claim approved</summary>
    APPROVED = 2,
    
    /// <summary>Claim denied</summary>
    DENIED = 3,
    
    /// <summary>Claim paid</summary>
    PAID = 4
}

/// <summary>
/// Insurance payout status.
/// LOCKED - DO NOT MODIFY VALUES.
/// </summary>
public enum PayoutStatus
{
    /// <summary>Payout pending</summary>
    PENDING = 0,
    
    /// <summary>Payout processed</summary>
    PROCESSED = 1,
    
    /// <summary>Payout failed</summary>
    FAILED = 2
}

/// <summary>
/// Audit finding status.
/// LOCKED - DO NOT MODIFY VALUES.
/// </summary>
public enum FindingStatus
{
    /// <summary>Finding open</summary>
    OPEN = 0,
    
    /// <summary>Finding in progress</summary>
    IN_PROGRESS = 1,
    
    /// <summary>Finding remediated</summary>
    REMEDIATED = 2,
    
    /// <summary>Finding closed</summary>
    CLOSED = 3,
    
    /// <summary>Finding accepted</summary>
    ACCEPTED = 4
}

// ═══ Domain/AdditionalModels.cs ═══



/// <summary>
/// Alias for TitleRegistration to support service interfaces.
/// </summary>
public class TitleRecord : TitleRegistration { }

/// <summary>
/// Alias for NetworkMember to support service interfaces.
/// </summary>
public class MemberBank : NetworkMember
{
    public MemberBankStatus Status { get; set; } = MemberBankStatus.PENDING;
    public DateTime? RegisteredAtUtc { get; set; }
    public DateTime? ActivatedAtUtc { get; set; }
    public new string? SuspensionReason { get; set; }
    public new string? TerminationReason { get; set; }
    public List<ServiceSubscription> ServiceSubscriptions { get; set; } = new();
}

/// <summary>
/// Beneficial owner record for custodial trust.
/// </summary>
public class BeneficialOwner
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid TitleId { get; set; }
    public string OwnerId { get; set; } = string.Empty;
    public string OwnerName { get; set; } = string.Empty;
    public decimal OwnershipPercentage { get; set; }
    public bool IsActive { get; set; } = true;
    public string? TerminationReason { get; set; }
    public DateTime? TerminatedAtUtc { get; set; }
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Liquidity backstop for reserve management.
/// </summary>
public class LiquidityBackstop
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid ReserveId { get; set; }
    public string Name { get; set; } = string.Empty;
    public decimal TotalCapacity { get; set; }
    public decimal AvailableCapacity { get; set; }
    public decimal UtilizedAmount { get; set; }
    public string Currency { get; set; } = "EUR";
    public bool IsActive { get; set; } = true;
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Backstop drawdown record.
/// </summary>
public class BackstopDrawdown
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid BackstopId { get; set; }
    public decimal Amount { get; set; }
    public string Currency { get; set; } = "EUR";
    public string Purpose { get; set; } = string.Empty;
    public BackstopDrawdownStatus Status { get; set; } = BackstopDrawdownStatus.Requested;
    public DateTime RequestedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime? ApprovedAtUtc { get; set; }
    public DateTime? DisbursedAtUtc { get; set; }
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Backstop replenishment record.
/// </summary>
public class BackstopReplenishment
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid BackstopId { get; set; }
    public decimal Amount { get; set; }
    public string Currency { get; set; } = "EUR";
    public string Source { get; set; } = string.Empty;
    public DateTime ReplenishedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Currency backing record for reserve.
/// </summary>
public class CurrencyBacking
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid ReserveId { get; set; }
    public string Currency { get; set; } = string.Empty;
    public decimal BackingRatio { get; set; }
    public decimal TotalBacked { get; set; }
    public decimal TotalIssued { get; set; }
    public DateTime LastUpdatedUtc { get; set; } = DateTime.UtcNow;
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Rebalancing event for reserve.
/// </summary>
public class RebalancingEvent
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid ReserveId { get; set; }
    public string Reason { get; set; } = string.Empty;
    public RebalancingStatus Status { get; set; } = RebalancingStatus.Initiated;
    public DateTime TriggeredAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime? CompletedAtUtc { get; set; }
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Forensic evidence for audit investigations.
/// </summary>
public class ForensicEvidence
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid InvestigationId { get; set; }
    public string EvidenceType { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public string ContentHash { get; set; } = string.Empty;
    public string? StorageLocation { get; set; }
    public bool IsCertifiedForCourt { get; set; }
    public string? CertifiedBy { get; set; }
    public DateTime? CertifiedAtUtc { get; set; }
    public DateTime CollectedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Public audit report.
/// </summary>
public class PublicAuditReport
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid AuthorityId { get; set; }
    public Guid? EngagementId { get; set; }
    public string Title { get; set; } = string.Empty;
    public string Summary { get; set; } = string.Empty;
    public string Findings { get; set; } = string.Empty;
    public string Recommendations { get; set; } = string.Empty;
    public bool IsPublished { get; set; }
    public DateTime? PublishedAtUtc { get; set; }
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Coverage rule for insurance fund.
/// </summary>
public class CoverageRule
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid FundId { get; set; }
    public string CoveredEntityId { get; set; } = string.Empty;
    public string EventType { get; set; } = string.Empty;
    public decimal CoverageLimit { get; set; }
    public decimal Deductible { get; set; }
    public bool IsActive { get; set; } = true;
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Waterfall tier record for insurance fund.
/// Named WaterfallTierRecord to avoid conflict with the WaterfallTier enum.
/// </summary>
public class WaterfallTierRecord
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid FundId { get; set; }
    public string Name { get; set; } = string.Empty;
    public int TierOrder { get; set; }
    public decimal AllocationPercentage { get; set; }
    public decimal MaxAbsorption { get; set; }
    public bool IsActive { get; set; } = true;
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Insurance payout record.
/// </summary>
public class InsurancePayout
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid ClaimId { get; set; }
    public decimal Amount { get; set; }
    public string Currency { get; set; } = "EUR";
    public PayoutStatus Status { get; set; } = PayoutStatus.PENDING;
    public DateTime? ProcessedAtUtc { get; set; }
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Default event for insurance fund.
/// </summary>
public class DefaultEvent
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid FundId { get; set; }
    public string EntityId { get; set; } = string.Empty;
    public string EventType { get; set; } = string.Empty;
    public decimal TotalLoss { get; set; }
    public string Currency { get; set; } = "EUR";
    public DateTime OccurredAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Service subscription for member bank.
/// </summary>
public class ServiceSubscription
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid MemberBankId { get; set; }
    public Guid ServiceId { get; set; }
    public SubscriptionStatus Status { get; set; } = SubscriptionStatus.ACTIVE;
    public DateTime SubscribedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime? CancelledAtUtc { get; set; }
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}

// ═══ Domain/ArbitrationCourt.cs ═══



/// <summary>
/// Financial Arbitration Court - Dispute registry, binding rulings, enforcement interface.
/// </summary>
public class ArbitrationCourt
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public string Name { get; set; } = "Kore Nation Financial Arbitration Court";
    public string Code { get; set; } = "KNFAC";
    public string LegalEntityId { get; set; } = string.Empty;
    
    public string ChiefArbitratorId { get; set; } = string.Empty;
    public string ChiefArbitratorName { get; set; } = string.Empty;
    
    public string ArbitrationRules { get; set; } = string.Empty;
    public string ArbitrationRulesHash { get; set; } = string.Empty;
    public int ArbitrationRulesVersion { get; set; } = 1;
    
    public List<Dispute> Disputes { get; set; } = new();
    public List<Arbitrator> Arbitrators { get; set; } = new();
    public List<ArbitrationRuling> Rulings { get; set; } = new();
    
    public bool IsActive { get; set; } = true;
    public DateTime EstablishedAtUtc { get; set; } = DateTime.UtcNow;
    
    public string CreatedBy { get; set; } = string.Empty;
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Arbitrator registered with the court.
/// </summary>
public class Arbitrator
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid ArbitrationCourtId { get; set; }
    public string ArbitratorNumber { get; set; } = string.Empty;
    
    public string PersonId { get; set; } = string.Empty;
    public string Name { get; set; } = string.Empty;
    public string Title { get; set; } = string.Empty;
    
    public List<string> Qualifications { get; set; } = new();
    public List<string> Specializations { get; set; } = new();
    public List<string> Languages { get; set; } = new();
    
    public int YearsExperience { get; set; }
    public string Biography { get; set; } = string.Empty;
    
    public DateTime AppointedAtUtc { get; set; }
    public DateTime? TermEndUtc { get; set; }
    
    public bool IsActive { get; set; } = true;
    public bool IsChiefArbitrator { get; set; }
    
    public List<Guid> DisputesAssigned { get; set; } = new();
    
    public string ArbitratorHash { get; set; } = string.Empty;
    public string LickSignature { get; set; } = string.Empty;
    
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Dispute filed with the Arbitration Court.
/// </summary>
public class Dispute
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid ArbitrationCourtId { get; set; }
    public string CaseNumber { get; set; } = string.Empty;
    
    public DisputeType Type { get; set; }
    public DisputeStatus Status { get; set; } = DisputeStatus.FILED;
    
    public string Title { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public string ClaimSummary { get; set; } = string.Empty;
    
    public string ClaimantId { get; set; } = string.Empty;
    public string ClaimantName { get; set; } = string.Empty;
    public string ClaimantType { get; set; } = string.Empty;
    public string? ClaimantCounselId { get; set; }
    public string? ClaimantCounselName { get; set; }
    
    public string RespondentId { get; set; } = string.Empty;
    public string RespondentName { get; set; } = string.Empty;
    public string RespondentType { get; set; } = string.Empty;
    public string? RespondentCounselId { get; set; }
    public string? RespondentCounselName { get; set; }
    
    public decimal? ClaimedAmount { get; set; }
    public string? ClaimedCurrency { get; set; }
    
    public DateTime FiledAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime? AcknowledgedAtUtc { get; set; }
    public DateTime? ResponseDeadlineUtc { get; set; }
    public DateTime? ResponseReceivedAtUtc { get; set; }
    
    public List<Guid> AssignedArbitratorIds { get; set; } = new();
    public Guid? PresidingArbitratorId { get; set; }
    
    public List<DisputeDocument> Documents { get; set; } = new();
    public List<DisputeHearing> Hearings { get; set; } = new();
    public List<DisputeSubmission> Submissions { get; set; } = new();
    
    public Guid? RulingId { get; set; }
    
    public DateTime? SettledAtUtc { get; set; }
    public string? SettlementTerms { get; set; }
    
    public DateTime? DismissedAtUtc { get; set; }
    public string? DismissalReason { get; set; }
    
    public string DisputeHash { get; set; } = string.Empty;
    public string LickSignature { get; set; } = string.Empty;
    
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Document submitted in a dispute.
/// </summary>
public class DisputeDocument
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid DisputeId { get; set; }
    public string DocumentNumber { get; set; } = string.Empty;
    public string DocumentType { get; set; } = string.Empty;
    public string Title { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public string SubmittedById { get; set; } = string.Empty;
    public string SubmittedByName { get; set; } = string.Empty;
    public DateTime SubmittedAtUtc { get; set; } = DateTime.UtcNow;
    public string StorageReference { get; set; } = string.Empty;
    public string DocumentHash { get; set; } = string.Empty;
    public bool IsConfidential { get; set; }
    public string LickSignature { get; set; } = string.Empty;
}

/// <summary>
/// Hearing scheduled in a dispute.
/// </summary>
public class DisputeHearing
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid DisputeId { get; set; }
    public string HearingNumber { get; set; } = string.Empty;
    public string HearingType { get; set; } = string.Empty;
    public DateTime ScheduledAtUtc { get; set; }
    public int DurationMinutes { get; set; }
    public string Location { get; set; } = string.Empty;
    public bool IsVirtual { get; set; }
    public string? VirtualMeetingLink { get; set; }
    public List<Guid> ArbitratorIds { get; set; } = new();
    public List<string> AttendeeIds { get; set; } = new();
    public bool IsCompleted { get; set; }
    public DateTime? CompletedAtUtc { get; set; }
    public string? TranscriptReference { get; set; }
    public string? TranscriptHash { get; set; }
    public string HearingHash { get; set; } = string.Empty;
}

/// <summary>
/// Written submission in a dispute.
/// </summary>
public class DisputeSubmission
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid DisputeId { get; set; }
    public string SubmissionNumber { get; set; } = string.Empty;
    public string SubmissionType { get; set; } = string.Empty;
    public string Title { get; set; } = string.Empty;
    public string Content { get; set; } = string.Empty;
    public string SubmittedById { get; set; } = string.Empty;
    public string SubmittedByName { get; set; } = string.Empty;
    public string SubmittedByParty { get; set; } = string.Empty;
    public DateTime SubmittedAtUtc { get; set; } = DateTime.UtcNow;
    public List<Guid> AttachedDocumentIds { get; set; } = new();
    public string SubmissionHash { get; set; } = string.Empty;
    public string LickSignature { get; set; } = string.Empty;
}

/// <summary>
/// Binding ruling issued by the Arbitration Court.
/// </summary>
public class ArbitrationRuling
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid ArbitrationCourtId { get; set; }
    public Guid DisputeId { get; set; }
    public string RulingNumber { get; set; } = string.Empty;
    
    public string RulingType { get; set; } = string.Empty;
    public bool IsFinal { get; set; }
    public bool IsBinding { get; set; } = true;
    
    public string Summary { get; set; } = string.Empty;
    public string FactualFindings { get; set; } = string.Empty;
    public string LegalAnalysis { get; set; } = string.Empty;
    public string Decision { get; set; } = string.Empty;
    public string Reasoning { get; set; } = string.Empty;
    
    public string DispositionForClaimant { get; set; } = string.Empty;
    public string DispositionForRespondent { get; set; } = string.Empty;
    
    public decimal? AwardedAmount { get; set; }
    public string? AwardedCurrency { get; set; }
    public string? CostsAllocation { get; set; }
    
    public List<RulingOrder> Orders { get; set; } = new();
    
    public DateTime IssuedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime EffectiveDateUtc { get; set; }
    public DateTime? AppealDeadlineUtc { get; set; }
    
    public List<Guid> ArbitratorIds { get; set; } = new();
    public Guid PresidingArbitratorId { get; set; }
    
    public bool IsAppealed { get; set; }
    public Guid? AppealDisputeId { get; set; }
    
    public List<EnforcementAction> EnforcementActions { get; set; } = new();
    
    public string RulingHash { get; set; } = string.Empty;
    public string ArbitratorSignatures { get; set; } = string.Empty;
    public string LickSignature { get; set; } = string.Empty;
    
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Order within a ruling.
/// </summary>
public class RulingOrder
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid RulingId { get; set; }
    public int OrderNumber { get; set; }
    public string OrderType { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public string ObligorId { get; set; } = string.Empty;
    public string ObligorName { get; set; } = string.Empty;
    public DateTime? ComplianceDeadlineUtc { get; set; }
    public bool IsComplied { get; set; }
    public DateTime? CompliedAtUtc { get; set; }
    public string? ComplianceEvidence { get; set; }
    public string OrderHash { get; set; } = string.Empty;
}

/// <summary>
/// Enforcement action for a ruling.
/// </summary>
public class EnforcementAction
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid RulingId { get; set; }
    public string ActionNumber { get; set; } = string.Empty;
    
    public string ActionType { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public string TargetEntityId { get; set; } = string.Empty;
    public string TargetEntityName { get; set; } = string.Empty;
    
    public DateTime InitiatedAtUtc { get; set; } = DateTime.UtcNow;
    public string InitiatedBy { get; set; } = string.Empty;
    
    public string? ExecutionMethod { get; set; }
    public string? ExecutionJurisdiction { get; set; }
    
    public bool IsExecuted { get; set; }
    public DateTime? ExecutedAtUtc { get; set; }
    public string? ExecutionResult { get; set; }
    
    public string ActionHash { get; set; } = string.Empty;
    public string LickSignature { get; set; } = string.Empty;
    
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}

// ═══ Domain/AuditAuthority.cs ═══



/// <summary>
/// Independent Audit Authority - Forensic access, public reports, court-admissible evidence.
/// Constitutional constraint: Cannot be overridden by any other authority.
/// </summary>
public class AuditAuthority
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public string Name { get; set; } = "Kore Nation Independent Audit Authority";
    public string Code { get; set; } = "KNIAA";
    public string LegalEntityId { get; set; } = string.Empty;
    
    public string ChiefAuditorId { get; set; } = string.Empty;
    public string ChiefAuditorName { get; set; } = string.Empty;
    
    public bool HasUnrestrictedAccess { get; set; } = true;
    public bool CannotBeOverridden { get; set; } = true;
    
    public List<AuditEngagement> Engagements { get; set; } = new();
    public List<AuditReport> Reports { get; set; } = new();
    public List<ForensicInvestigation> ForensicInvestigations { get; set; } = new();
    public List<GovernanceAudit> GovernanceAudits { get; set; } = new();
    
    public bool IsActive { get; set; } = true;
    public DateTime EstablishedAtUtc { get; set; } = DateTime.UtcNow;
    
    public string CreatedBy { get; set; } = string.Empty;
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Audit engagement conducted by the Audit Authority.
/// </summary>
public class AuditEngagement
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid AuditAuthorityId { get; set; }
    public string EngagementNumber { get; set; } = string.Empty;
    
    public AuditType AuditType { get; set; }
    public string EngagementTitle { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    
    public string AuditeeId { get; set; } = string.Empty;
    public string AuditeeName { get; set; } = string.Empty;
    public string AuditeeType { get; set; } = string.Empty;
    
    public string Scope { get; set; } = string.Empty;
    public string Objectives { get; set; } = string.Empty;
    public string Methodology { get; set; } = string.Empty;
    
    public DateTime PlanningStartUtc { get; set; }
    public DateTime FieldworkStartUtc { get; set; }
    public DateTime FieldworkEndUtc { get; set; }
    public DateTime ReportingDeadlineUtc { get; set; }
    
    public string LeadAuditorId { get; set; } = string.Empty;
    public string LeadAuditorName { get; set; } = string.Empty;
    public List<AuditTeamMember> TeamMembers { get; set; } = new();
    
    public List<AuditFinding> Findings { get; set; } = new();
    public List<AuditEvidence> Evidence { get; set; } = new();
    
    public Guid? ReportId { get; set; }
    
    public bool IsCompleted { get; set; }
    public DateTime? CompletedAtUtc { get; set; }
    
    public string EngagementHash { get; set; } = string.Empty;
    public string LickSignature { get; set; } = string.Empty;
    
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Member of an audit team.
/// </summary>
public class AuditTeamMember
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid EngagementId { get; set; }
    public string AuditorId { get; set; } = string.Empty;
    public string AuditorName { get; set; } = string.Empty;
    public string Role { get; set; } = string.Empty;
    public string Qualifications { get; set; } = string.Empty;
    public DateTime AssignedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Finding from an audit engagement.
/// </summary>
public class AuditFinding
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid EngagementId { get; set; }
    public string FindingNumber { get; set; } = string.Empty;
    
    public string Category { get; set; } = string.Empty;
    public string Severity { get; set; } = string.Empty;
    public string Title { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    
    public string Condition { get; set; } = string.Empty;
    public string Criteria { get; set; } = string.Empty;
    public string Cause { get; set; } = string.Empty;
    public string Effect { get; set; } = string.Empty;
    
    public string Recommendation { get; set; } = string.Empty;
    public string? ManagementResponse { get; set; }
    public DateTime? ManagementResponseDateUtc { get; set; }
    
    public List<Guid> EvidenceIds { get; set; } = new();
    
    public bool IsRemediated { get; set; }
    public DateTime? RemediatedAtUtc { get; set; }
    public string? RemediationEvidence { get; set; }
    
    public string FindingHash { get; set; } = string.Empty;
    
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Evidence collected during an audit - court-admissible.
/// </summary>
public class AuditEvidence
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid EngagementId { get; set; }
    public string EvidenceNumber { get; set; } = string.Empty;
    
    public string EvidenceType { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public string Source { get; set; } = string.Empty;
    
    public string? DocumentReference { get; set; }
    public string? DocumentHash { get; set; }
    public string? StorageLocation { get; set; }
    
    public DateTime CollectedAtUtc { get; set; } = DateTime.UtcNow;
    public string CollectedBy { get; set; } = string.Empty;
    
    public bool IsCourtAdmissible { get; set; } = true;
    public string ChainOfCustody { get; set; } = string.Empty;
    
    public string EvidenceHash { get; set; } = string.Empty;
    public string? PreviousEvidenceHash { get; set; }
    public string LickSignature { get; set; } = string.Empty;
    
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Audit report - public or restricted.
/// </summary>
public class AuditReport
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid AuditAuthorityId { get; set; }
    public Guid EngagementId { get; set; }
    public string ReportNumber { get; set; } = string.Empty;
    
    public string Title { get; set; } = string.Empty;
    public AuditReportClassification Classification { get; set; }
    
    public string ExecutiveSummary { get; set; } = string.Empty;
    public string Scope { get; set; } = string.Empty;
    public string Methodology { get; set; } = string.Empty;
    public string Findings { get; set; } = string.Empty;
    public string Conclusions { get; set; } = string.Empty;
    public string Recommendations { get; set; } = string.Empty;
    
    public string Opinion { get; set; } = string.Empty;
    public string OpinionType { get; set; } = string.Empty;
    
    public DateTime ReportDateUtc { get; set; } = DateTime.UtcNow;
    public DateTime PeriodStartUtc { get; set; }
    public DateTime PeriodEndUtc { get; set; }
    
    public string SignedById { get; set; } = string.Empty;
    public string SignedByName { get; set; } = string.Empty;
    public DateTime SignedAtUtc { get; set; }
    
    public bool IsPublished { get; set; }
    public DateTime? PublishedAtUtc { get; set; }
    public string? PublicRepositoryReference { get; set; }
    
    public string ReportHash { get; set; } = string.Empty;
    public string SignatureHash { get; set; } = string.Empty;
    public string LickSignature { get; set; } = string.Empty;
    
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Forensic investigation with full access rights.
/// </summary>
public class ForensicInvestigation
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid AuditAuthorityId { get; set; }
    public string InvestigationNumber { get; set; } = string.Empty;
    
    public string Title { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public string Allegations { get; set; } = string.Empty;
    
    public string SubjectId { get; set; } = string.Empty;
    public string SubjectName { get; set; } = string.Empty;
    public string SubjectType { get; set; } = string.Empty;
    
    public DateTime InitiatedAtUtc { get; set; } = DateTime.UtcNow;
    public string InitiatedBy { get; set; } = string.Empty;
    public string InitiationReason { get; set; } = string.Empty;
    
    public string LeadInvestigatorId { get; set; } = string.Empty;
    public string LeadInvestigatorName { get; set; } = string.Empty;
    
    public List<ForensicAccessRequest> AccessRequests { get; set; } = new();
    public List<AuditEvidence> Evidence { get; set; } = new();
    
    public string? Findings { get; set; }
    public string? Conclusions { get; set; }
    public string? Recommendations { get; set; }
    
    public bool IsCompleted { get; set; }
    public DateTime? CompletedAtUtc { get; set; }
    
    public bool ReferredToLaw { get; set; }
    public string? LawEnforcementReference { get; set; }
    public DateTime? ReferredAtUtc { get; set; }
    
    public string InvestigationHash { get; set; } = string.Empty;
    public string LickSignature { get; set; } = string.Empty;
    
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Forensic access request - cannot be denied.
/// </summary>
public class ForensicAccessRequest
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid InvestigationId { get; set; }
    public string RequestNumber { get; set; } = string.Empty;
    
    public string TargetSystem { get; set; } = string.Empty;
    public string TargetEntity { get; set; } = string.Empty;
    public string DataRequested { get; set; } = string.Empty;
    public string Purpose { get; set; } = string.Empty;
    
    public DateTime RequestedAtUtc { get; set; } = DateTime.UtcNow;
    public string RequestedBy { get; set; } = string.Empty;
    
    public bool IsGranted { get; set; } = true;
    public DateTime? GrantedAtUtc { get; set; }
    public DateTime? AccessedAtUtc { get; set; }
    
    public string? DataReceivedHash { get; set; }
    
    public string RequestHash { get; set; } = string.Empty;
    public string LickSignature { get; set; } = string.Empty;
    
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Governance audit of sovereign institutions.
/// </summary>
public class GovernanceAudit
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid AuditAuthorityId { get; set; }
    public string AuditNumber { get; set; } = string.Empty;
    
    public string InstitutionId { get; set; } = string.Empty;
    public string InstitutionName { get; set; } = string.Empty;
    public string InstitutionType { get; set; } = string.Empty;
    
    public string Scope { get; set; } = string.Empty;
    public string Objectives { get; set; } = string.Empty;
    
    public DateTime AuditPeriodStart { get; set; }
    public DateTime AuditPeriodEnd { get; set; }
    
    public List<GovernanceControl> ControlsAssessed { get; set; } = new();
    
    public string OverallAssessment { get; set; } = string.Empty;
    public string Findings { get; set; } = string.Empty;
    public string Recommendations { get; set; } = string.Empty;
    
    public bool IsCompleted { get; set; }
    public DateTime? CompletedAtUtc { get; set; }
    
    public Guid? ReportId { get; set; }
    
    public string AuditHash { get; set; } = string.Empty;
    public string LickSignature { get; set; } = string.Empty;
    
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Governance control assessed during audit.
/// </summary>
public class GovernanceControl
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid GovernanceAuditId { get; set; }
    public string ControlId { get; set; } = string.Empty;
    public string ControlName { get; set; } = string.Empty;
    public string ControlCategory { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public string ExpectedBehavior { get; set; } = string.Empty;
    public string ActualBehavior { get; set; } = string.Empty;
    public string Assessment { get; set; } = string.Empty;
    public bool IsEffective { get; set; }
    public string? Deficiency { get; set; }
    public string ControlHash { get; set; } = string.Empty;
}

// ═══ Domain/CentralBank.cs ═══



/// <summary>
/// Central Bank - Monetary authority with licensing, supervision, and lender of last resort functions.
/// Constitutional constraint: Cannot be compelled by Treasury to issue money.
/// </summary>
public class CentralBank
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public string Name { get; set; } = "Kore Nation Central Bank";
    public string Code { get; set; } = "KNCB";
    public string LegalEntityId { get; set; } = string.Empty;
    
    public string BaseCurrency { get; set; } = "KNT";
    public List<string> SupportedCurrencies { get; set; } = new() { "EUR", "USD", "ZAR", "USDT", "USDC", "BTC", "ETH", "BNB", "SOL" };
    
    public decimal BaseInterestRate { get; set; }
    public decimal ReserveRequirement { get; set; } = 0.10m;
    public decimal CapitalAdequacyMinimum { get; set; } = 0.08m;
    
    public List<License> IssuedLicenses { get; set; } = new();
    public List<SupervisoryAction> SupervisoryActions { get; set; } = new();
    public List<ResolutionAction> ResolutionActions { get; set; } = new();
    public List<MonetaryPolicyDecision> PolicyDecisions { get; set; } = new();
    public List<LenderOfLastResortFacility> LolrFacilities { get; set; } = new();
    
    public bool IsActive { get; set; } = true;
    public DateTime EstablishedAtUtc { get; set; } = DateTime.UtcNow;
    public string GovernorId { get; set; } = string.Empty;
    public string GovernorName { get; set; } = string.Empty;
    
    public string CreatedBy { get; set; } = string.Empty;
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// License issued by the Central Bank to financial institutions.
/// </summary>
public class License
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid CentralBankId { get; set; }
    public string LicenseNumber { get; set; } = string.Empty;
    
    public LicenseType Type { get; set; }
    public LicenseStatus Status { get; set; } = LicenseStatus.PENDING;
    
    public string LicenseeId { get; set; } = string.Empty;
    public string LicenseeName { get; set; } = string.Empty;
    public string LicenseeLegalEntityId { get; set; } = string.Empty;
    public string LicenseeJurisdiction { get; set; } = string.Empty;
    
    public List<string> AuthorizedActivities { get; set; } = new();
    public List<string> Restrictions { get; set; } = new();
    public List<LicenseCondition> Conditions { get; set; } = new();
    
    public decimal? MinimumCapital { get; set; }
    public decimal? MaximumExposure { get; set; }
    
    public DateTime ApplicationDateUtc { get; set; }
    public DateTime? GrantedDateUtc { get; set; }
    public DateTime? EffectiveDateUtc { get; set; }
    public DateTime? ExpiryDateUtc { get; set; }
    public DateTime? SuspendedDateUtc { get; set; }
    public DateTime? RevokedDateUtc { get; set; }
    
    public string? SuspensionReason { get; set; }
    public string? RevocationReason { get; set; }
    
    public List<LicenseReview> Reviews { get; set; } = new();
    
    public string LicenseHash { get; set; } = string.Empty;
    public string LickSignature { get; set; } = string.Empty;
    
    public string CreatedBy { get; set; } = string.Empty;
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Condition attached to a license.
/// </summary>
public class LicenseCondition
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid LicenseId { get; set; }
    public string ConditionCode { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public string ComplianceRequirement { get; set; } = string.Empty;
    public DateTime? DeadlineUtc { get; set; }
    public bool IsMet { get; set; }
    public DateTime? MetAtUtc { get; set; }
    public string? Evidence { get; set; }
}

/// <summary>
/// Review of a license.
/// </summary>
public class LicenseReview
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid LicenseId { get; set; }
    public string ReviewType { get; set; } = string.Empty;
    public DateTime ReviewDateUtc { get; set; }
    public string ReviewerId { get; set; } = string.Empty;
    public string ReviewerName { get; set; } = string.Empty;
    public string Findings { get; set; } = string.Empty;
    public string Recommendations { get; set; } = string.Empty;
    public LicenseStatus RecommendedStatus { get; set; }
    public string ReviewHash { get; set; } = string.Empty;
}

/// <summary>
/// Supervisory action taken by the Central Bank.
/// </summary>
public class SupervisoryAction
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid CentralBankId { get; set; }
    public Guid? LicenseId { get; set; }
    public string ActionNumber { get; set; } = string.Empty;
    
    public SupervisoryActionType ActionType { get; set; }
    public string TargetEntityId { get; set; } = string.Empty;
    public string TargetEntityName { get; set; } = string.Empty;
    
    public string Description { get; set; } = string.Empty;
    public string Findings { get; set; } = string.Empty;
    public string RequiredActions { get; set; } = string.Empty;
    
    public DateTime InitiatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime? DeadlineUtc { get; set; }
    public DateTime? CompletedAtUtc { get; set; }
    
    public string SupervisorId { get; set; } = string.Empty;
    public string SupervisorName { get; set; } = string.Empty;
    
    public bool IsCompliant { get; set; }
    public string? ComplianceEvidence { get; set; }
    
    public List<SupervisoryFinding> DetailedFindings { get; set; } = new();
    
    public string ActionHash { get; set; } = string.Empty;
    public string LickSignature { get; set; } = string.Empty;
    
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Detailed finding from a supervisory action.
/// </summary>
public class SupervisoryFinding
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid SupervisoryActionId { get; set; }
    public string FindingCode { get; set; } = string.Empty;
    public string Category { get; set; } = string.Empty;
    public string Severity { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public string Evidence { get; set; } = string.Empty;
    public string RequiredRemediation { get; set; } = string.Empty;
    public DateTime? RemediationDeadlineUtc { get; set; }
    public bool IsRemediated { get; set; }
    public DateTime? RemediatedAtUtc { get; set; }
}

/// <summary>
/// Resolution action for failing institutions.
/// </summary>
public class ResolutionAction
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid CentralBankId { get; set; }
    public Guid LicenseId { get; set; }
    public string ActionNumber { get; set; } = string.Empty;
    
    public ResolutionActionType ActionType { get; set; }
    public string TargetEntityId { get; set; } = string.Empty;
    public string TargetEntityName { get; set; } = string.Empty;
    
    public string TriggerEvent { get; set; } = string.Empty;
    public string Justification { get; set; } = string.Empty;
    public string ResolutionPlan { get; set; } = string.Empty;
    
    public decimal? EstimatedLoss { get; set; }
    public decimal? RecoveryEstimate { get; set; }
    public string Currency { get; set; } = "EUR";
    
    public DateTime InitiatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime? CompletedAtUtc { get; set; }
    
    public string ResolutionAuthorityId { get; set; } = string.Empty;
    public string ResolutionAuthorityName { get; set; } = string.Empty;
    
    public List<ResolutionMilestone> Milestones { get; set; } = new();
    public List<AffectedCreditor> AffectedCreditors { get; set; } = new();
    
    public string ActionHash { get; set; } = string.Empty;
    public string LickSignature { get; set; } = string.Empty;
    
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Milestone in a resolution action.
/// </summary>
public class ResolutionMilestone
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid ResolutionActionId { get; set; }
    public string MilestoneName { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public DateTime PlannedDateUtc { get; set; }
    public DateTime? ActualDateUtc { get; set; }
    public bool IsCompleted { get; set; }
    public string? CompletionEvidence { get; set; }
}

/// <summary>
/// Creditor affected by a resolution action.
/// </summary>
public class AffectedCreditor
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid ResolutionActionId { get; set; }
    public string CreditorId { get; set; } = string.Empty;
    public string CreditorName { get; set; } = string.Empty;
    public string CreditorType { get; set; } = string.Empty;
    public decimal ClaimAmount { get; set; }
    public string Currency { get; set; } = "EUR";
    public WaterfallTier WaterfallPosition { get; set; }
    public decimal? RecoveryAmount { get; set; }
    public decimal? HaircutPercentage { get; set; }
    public DateTime? PayoutDateUtc { get; set; }
}

/// <summary>
/// Monetary policy decision by the Central Bank.
/// </summary>
public class MonetaryPolicyDecision
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid CentralBankId { get; set; }
    public string DecisionNumber { get; set; } = string.Empty;
    
    public string PolicyType { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public string Rationale { get; set; } = string.Empty;
    
    public decimal? PreviousRate { get; set; }
    public decimal? NewRate { get; set; }
    public string? RateType { get; set; }
    
    public DateTime DecisionDateUtc { get; set; } = DateTime.UtcNow;
    public DateTime EffectiveDateUtc { get; set; }
    
    public List<string> VotingMembers { get; set; } = new();
    public int VotesInFavor { get; set; }
    public int VotesAgainst { get; set; }
    public int Abstentions { get; set; }
    
    public string DecisionHash { get; set; } = string.Empty;
    public string LickSignature { get; set; } = string.Empty;
    
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Lender of Last Resort facility provided by the Central Bank.
/// </summary>
public class LenderOfLastResortFacility
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid CentralBankId { get; set; }
    public Guid LicenseId { get; set; }
    public string FacilityNumber { get; set; } = string.Empty;
    
    public string BorrowerId { get; set; } = string.Empty;
    public string BorrowerName { get; set; } = string.Empty;
    
    public decimal FacilityAmount { get; set; }
    public decimal DrawnAmount { get; set; }
    public string Currency { get; set; } = "EUR";
    
    public decimal InterestRate { get; set; }
    public decimal PenaltyRate { get; set; }
    
    public string CollateralDescription { get; set; } = string.Empty;
    public decimal CollateralValue { get; set; }
    public decimal HaircutPercentage { get; set; }
    
    public DateTime GrantedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime MaturityDateUtc { get; set; }
    public DateTime? RepaidAtUtc { get; set; }
    
    public bool IsEmergency { get; set; }
    public string Justification { get; set; } = string.Empty;
    
    public List<LolrDrawdown> Drawdowns { get; set; } = new();
    public List<LolrRepayment> Repayments { get; set; } = new();
    
    public string FacilityHash { get; set; } = string.Empty;
    public string LickSignature { get; set; } = string.Empty;
    
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Drawdown from a LOLR facility.
/// </summary>
public class LolrDrawdown
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid FacilityId { get; set; }
    public decimal Amount { get; set; }
    public string Currency { get; set; } = "EUR";
    public DateTime DrawdownDateUtc { get; set; } = DateTime.UtcNow;
    public string Purpose { get; set; } = string.Empty;
    public string DrawdownHash { get; set; } = string.Empty;
}

/// <summary>
/// Repayment to a LOLR facility.
/// </summary>
public class LolrRepayment
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid FacilityId { get; set; }
    public decimal PrincipalAmount { get; set; }
    public decimal InterestAmount { get; set; }
    public decimal? PenaltyAmount { get; set; }
    public string Currency { get; set; } = "EUR";
    public DateTime RepaymentDateUtc { get; set; } = DateTime.UtcNow;
    public string RepaymentHash { get; set; } = string.Empty;
}

/// <summary>
/// Capital rule enforced by the Central Bank.
/// </summary>
public class CapitalRule
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid CentralBankId { get; set; }
    public string RuleCode { get; set; } = string.Empty;
    public string RuleName { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    
    public string ApplicableTo { get; set; } = string.Empty;
    public decimal MinimumRatio { get; set; }
    public string RatioType { get; set; } = string.Empty;
    
    public string BaselReference { get; set; } = string.Empty;
    public bool IsActive { get; set; } = true;
    
    public DateTime EffectiveDateUtc { get; set; }
    public DateTime? SupersededDateUtc { get; set; }
    
    public string RuleHash { get; set; } = string.Empty;
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
}

// ═══ Domain/CommonwealthReserve.cs ═══



/// <summary>
/// Commonwealth Sovereign Reserve - Reserve asset registry with multi-currency backing and proof-of-reserves.
/// Provides liquidity backstop for the sovereign financial system.
/// </summary>
public class CommonwealthReserve
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public string Name { get; set; } = "Kore Nation Commonwealth Sovereign Reserve";
    public string Code { get; set; } = "KNCSR";
    public string LegalEntityId { get; set; } = string.Empty;
    
    public decimal TotalReserveValue { get; set; }
    public string ValuationCurrency { get; set; } = "EUR";
    public DateTime LastValuationUtc { get; set; }
    
    public decimal MinimumReserveRatio { get; set; } = 0.20m;
    public decimal CurrentReserveRatio { get; set; }
    public decimal LiquidityBackstopLimit { get; set; }
    
    public List<ReserveAsset> Assets { get; set; } = new();
    public List<ProofOfReserves> ProofOfReservesHistory { get; set; } = new();
    public List<LiquidityBackstopDrawdown> BackstopDrawdowns { get; set; } = new();
    public List<ReserveRebalancing> Rebalancings { get; set; } = new();
    
    public bool IsActive { get; set; } = true;
    public string CustodianId { get; set; } = string.Empty;
    public string CustodianName { get; set; } = string.Empty;
    
    public string CreatedBy { get; set; } = string.Empty;
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Reserve asset held by the Commonwealth Reserve.
/// </summary>
public class ReserveAsset
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid ReserveId { get; set; }
    public string AssetCode { get; set; } = string.Empty;
    public string AssetName { get; set; } = string.Empty;
    
    public ReserveAssetType AssetType { get; set; }
    public string Description { get; set; } = string.Empty;
    
    public decimal Quantity { get; set; }
    public string Unit { get; set; } = string.Empty;
    public decimal UnitValue { get; set; }
    public decimal TotalValue { get; set; }
    public string ValuationCurrency { get; set; } = "EUR";
    
    public string? Isin { get; set; }
    public string? Cusip { get; set; }
    public string? BlockchainAddress { get; set; }
    public string? BlockchainNetwork { get; set; }
    
    public string CustodianId { get; set; } = string.Empty;
    public string CustodianName { get; set; } = string.Empty;
    public string CustodianAccountReference { get; set; } = string.Empty;
    
    public string Location { get; set; } = string.Empty;
    public string Jurisdiction { get; set; } = string.Empty;
    
    public DateTime AcquiredAtUtc { get; set; }
    public decimal AcquisitionCost { get; set; }
    public string AcquisitionCurrency { get; set; } = "EUR";
    
    public DateTime LastValuationUtc { get; set; }
    public string ValuationSource { get; set; } = string.Empty;
    
    public bool IsEncumbered { get; set; }
    public string? EncumbranceDetails { get; set; }
    
    public bool IsActive { get; set; } = true;
    public DateTime? DisposedAtUtc { get; set; }
    public string? DisposalReason { get; set; }
    
    public List<AssetValuation> ValuationHistory { get; set; } = new();
    
    public string AssetHash { get; set; } = string.Empty;
    public string LickSignature { get; set; } = string.Empty;
    
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Historical valuation of a reserve asset.
/// </summary>
public class AssetValuation
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid AssetId { get; set; }
    public decimal UnitValue { get; set; }
    public decimal TotalValue { get; set; }
    public string Currency { get; set; } = "EUR";
    public string ValuationSource { get; set; } = string.Empty;
    public string ValuationMethod { get; set; } = string.Empty;
    public DateTime ValuationDateUtc { get; set; } = DateTime.UtcNow;
    public string ValuedBy { get; set; } = string.Empty;
    public string ValuationHash { get; set; } = string.Empty;
}

/// <summary>
/// Proof of reserves attestation.
/// </summary>
public class ProofOfReserves
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid ReserveId { get; set; }
    public string AttestationNumber { get; set; } = string.Empty;
    
    public ProofOfReservesStatus Status { get; set; } = ProofOfReservesStatus.PENDING;
    
    public decimal TotalAssetsValue { get; set; }
    public decimal TotalLiabilitiesValue { get; set; }
    public decimal NetReserveValue { get; set; }
    public string ValuationCurrency { get; set; } = "EUR";
    
    public DateTime AttestationDateUtc { get; set; } = DateTime.UtcNow;
    public DateTime CutoffDateUtc { get; set; }
    
    public string AuditorId { get; set; } = string.Empty;
    public string AuditorName { get; set; } = string.Empty;
    public string AuditorLicense { get; set; } = string.Empty;
    
    public string Methodology { get; set; } = string.Empty;
    public string Scope { get; set; } = string.Empty;
    public string Findings { get; set; } = string.Empty;
    public string? Discrepancies { get; set; }
    
    public List<ProofOfReservesAssetLine> AssetLines { get; set; } = new();
    
    public string MerkleRoot { get; set; } = string.Empty;
    public string AttestationHash { get; set; } = string.Empty;
    public string AuditorSignature { get; set; } = string.Empty;
    
    public bool IsPublished { get; set; }
    public DateTime? PublishedAtUtc { get; set; }
    public string? PublicRepositoryReference { get; set; }
    
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Line item in a proof of reserves attestation.
/// </summary>
public class ProofOfReservesAssetLine
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid ProofOfReservesId { get; set; }
    public Guid AssetId { get; set; }
    public string AssetCode { get; set; } = string.Empty;
    public ReserveAssetType AssetType { get; set; }
    public decimal ReportedValue { get; set; }
    public decimal VerifiedValue { get; set; }
    public decimal? Discrepancy { get; set; }
    public string Currency { get; set; } = "EUR";
    public bool IsVerified { get; set; }
    public string? VerificationNotes { get; set; }
    public string LineHash { get; set; } = string.Empty;
}

/// <summary>
/// Liquidity backstop drawdown from the reserve.
/// </summary>
public class LiquidityBackstopDrawdown
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid ReserveId { get; set; }
    public string DrawdownNumber { get; set; } = string.Empty;
    
    public string RequestorId { get; set; } = string.Empty;
    public string RequestorName { get; set; } = string.Empty;
    
    public decimal RequestedAmount { get; set; }
    public decimal ApprovedAmount { get; set; }
    public decimal DisbursedAmount { get; set; }
    public string Currency { get; set; } = "EUR";
    
    public string Purpose { get; set; } = string.Empty;
    public string Justification { get; set; } = string.Empty;
    
    public DateTime RequestedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime? ApprovedAtUtc { get; set; }
    public DateTime? DisbursedAtUtc { get; set; }
    public DateTime? RepaidAtUtc { get; set; }
    
    public string ApprovedBy { get; set; } = string.Empty;
    public string? RejectionReason { get; set; }
    
    public decimal? RepaidAmount { get; set; }
    public decimal? InterestPaid { get; set; }
    
    public bool IsEmergency { get; set; }
    public bool RequiresDaoApproval { get; set; }
    public Guid? DaoProposalId { get; set; }
    
    public string DrawdownHash { get; set; } = string.Empty;
    public string LickSignature { get; set; } = string.Empty;
    
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Reserve rebalancing operation.
/// </summary>
public class ReserveRebalancing
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid ReserveId { get; set; }
    public string RebalancingNumber { get; set; } = string.Empty;
    
    public string Reason { get; set; } = string.Empty;
    public string Strategy { get; set; } = string.Empty;
    
    public DateTime PlannedDateUtc { get; set; }
    public DateTime? ExecutedAtUtc { get; set; }
    
    public List<RebalancingTrade> Trades { get; set; } = new();
    
    public decimal TotalValueBefore { get; set; }
    public decimal TotalValueAfter { get; set; }
    public string Currency { get; set; } = "EUR";
    
    public string ApprovedBy { get; set; } = string.Empty;
    public string ExecutedBy { get; set; } = string.Empty;
    
    public string RebalancingHash { get; set; } = string.Empty;
    public string LickSignature { get; set; } = string.Empty;
    
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Trade executed as part of a rebalancing.
/// </summary>
public class RebalancingTrade
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid RebalancingId { get; set; }
    public string TradeType { get; set; } = string.Empty;
    public Guid? SellAssetId { get; set; }
    public Guid? BuyAssetId { get; set; }
    public decimal SellQuantity { get; set; }
    public decimal BuyQuantity { get; set; }
    public decimal ExecutionPrice { get; set; }
    public string Currency { get; set; } = "EUR";
    public DateTime ExecutedAtUtc { get; set; }
    public string TradeHash { get; set; } = string.Empty;
}

// ═══ Domain/ConstitutionalModels.cs ═══



/// <summary>
/// Represents a constitutional invariant record that must be enforced across the sovereign system.
/// Named ConstitutionalInvariantRecord to avoid conflict with the ConstitutionalInvariant enum.
/// </summary>
public class ConstitutionalInvariantRecord
{
    public Guid Id { get; set; }
    public Guid? DaoId { get; set; }
    public string Name { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public ConstitutionalInvariantType Type { get; set; }
    public bool IsActive { get; set; }
    public DateTime CreatedAtUtc { get; set; }
    public DateTime ModifiedAtUtc { get; set; }
}

/// <summary>
/// Represents an entry in the public repository (immutable).
/// </summary>
public class PublicRepositoryEntry
{
    public Guid Id { get; set; }
    public string EntryType { get; set; } = string.Empty;
    public string Content { get; set; } = string.Empty;
    public string ContentHash { get; set; } = string.Empty;
    public string? PublishedBy { get; set; }
    public DateTime PublishedAtUtc { get; set; }
    public DateTime CreatedAtUtc { get; set; }
    public DateTime ModifiedAtUtc { get; set; }
}

/// <summary>
/// Log entry for dual control operations.
/// </summary>
public class DualControlLog
{
    public Guid Id { get; set; }
    public string OperationType { get; set; } = string.Empty;
    public string InitiatorId { get; set; } = string.Empty;
    public string? InitiatorName { get; set; }
    public string ApproverId { get; set; } = string.Empty;
    public string? ApproverName { get; set; }
    public bool IsValid { get; set; }
    public string? Notes { get; set; }
    public DateTime LoggedAtUtc { get; set; }
    public DateTime CreatedAtUtc { get; set; }
    public DateTime ModifiedAtUtc { get; set; }
}

// ═══ Domain/CustodialTrust.cs ═══



/// <summary>
/// Custodial Trust & Title Registry - Legal title registry with beneficial ownership tracking.
/// Implements vault attestations and non-rehypothecation controls.
/// </summary>
public class CustodialTrust
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public string Name { get; set; } = "Kore Nation Custodial Trust";
    public string Code { get; set; } = "KNCT";
    public string LegalEntityId { get; set; } = string.Empty;
    
    public string TrusteeId { get; set; } = string.Empty;
    public string TrusteeName { get; set; } = string.Empty;
    public string TrustDeed { get; set; } = string.Empty;
    public string TrustDeedHash { get; set; } = string.Empty;
    
    public List<TitleRegistration> TitleRegistry { get; set; } = new();
    public List<BeneficialOwnership> BeneficialOwnerships { get; set; } = new();
    public List<VaultAttestation> VaultAttestations { get; set; } = new();
    public List<RehypothecationControl> RehypothecationControls { get; set; } = new();
    
    public bool IsActive { get; set; } = true;
    public DateTime EstablishedAtUtc { get; set; } = DateTime.UtcNow;
    
    public string CreatedBy { get; set; } = string.Empty;
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Title registration in the legal title registry.
/// </summary>
public class TitleRegistration
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid CustodialTrustId { get; set; }
    public string TitleNumber { get; set; } = string.Empty;
    
    public TitleType TitleType { get; set; }
    public string Description { get; set; } = string.Empty;
    
    public string AssetId { get; set; } = string.Empty;
    public string AssetDescription { get; set; } = string.Empty;
    public string AssetType { get; set; } = string.Empty;
    
    public decimal? AssetValue { get; set; }
    public string? ValuationCurrency { get; set; }
    public DateTime? ValuationDateUtc { get; set; }
    
    public string LegalOwnerId { get; set; } = string.Empty;
    public string LegalOwnerName { get; set; } = string.Empty;
    public string LegalOwnerJurisdiction { get; set; } = string.Empty;
    
    public string? PreviousOwnerId { get; set; }
    public string? PreviousOwnerName { get; set; }
    
    public DateTime RegistrationDateUtc { get; set; } = DateTime.UtcNow;
    public DateTime? TransferDateUtc { get; set; }
    
    public bool IsEncumbered { get; set; }
    public List<TitleEncumbrance> Encumbrances { get; set; } = new();
    
    public List<TitleTransfer> TransferHistory { get; set; } = new();
    
    public bool IsActive { get; set; } = true;
    public DateTime? CancelledAtUtc { get; set; }
    public string? CancellationReason { get; set; }
    
    public string TitleHash { get; set; } = string.Empty;
    public string? PreviousTitleHash { get; set; }
    public string LickSignature { get; set; } = string.Empty;
    
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Encumbrance on a title.
/// </summary>
public class TitleEncumbrance
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid TitleRegistrationId { get; set; }
    public string EncumbranceType { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public string EncumbranceHolderId { get; set; } = string.Empty;
    public string EncumbranceHolderName { get; set; } = string.Empty;
    public decimal? SecuredAmount { get; set; }
    public string? Currency { get; set; }
    public DateTime RegisteredAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime? ReleasedAtUtc { get; set; }
    public bool IsActive { get; set; } = true;
    public string EncumbranceHash { get; set; } = string.Empty;
}

/// <summary>
/// Transfer of title.
/// </summary>
public class TitleTransfer
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid TitleRegistrationId { get; set; }
    public string TransferNumber { get; set; } = string.Empty;
    public string TransferorId { get; set; } = string.Empty;
    public string TransferorName { get; set; } = string.Empty;
    public string TransfereeId { get; set; } = string.Empty;
    public string TransfereeName { get; set; } = string.Empty;
    public string TransferReason { get; set; } = string.Empty;
    public decimal? Consideration { get; set; }
    public string? Currency { get; set; }
    public DateTime TransferDateUtc { get; set; } = DateTime.UtcNow;
    public string AuthorizedBy { get; set; } = string.Empty;
    public string TransferHash { get; set; } = string.Empty;
    public string LickSignature { get; set; } = string.Empty;
}

/// <summary>
/// Beneficial ownership record.
/// </summary>
public class BeneficialOwnership
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid CustodialTrustId { get; set; }
    public Guid? TitleRegistrationId { get; set; }
    public string OwnershipNumber { get; set; } = string.Empty;
    
    public string AssetId { get; set; } = string.Empty;
    public string AssetDescription { get; set; } = string.Empty;
    
    public string LegalOwnerId { get; set; } = string.Empty;
    public string LegalOwnerName { get; set; } = string.Empty;
    
    public string BeneficialOwnerId { get; set; } = string.Empty;
    public string BeneficialOwnerName { get; set; } = string.Empty;
    public string BeneficialOwnerType { get; set; } = string.Empty;
    public string BeneficialOwnerJurisdiction { get; set; } = string.Empty;
    
    public decimal OwnershipPercentage { get; set; } = 100m;
    public string OwnershipBasis { get; set; } = string.Empty;
    
    public DateTime EffectiveDateUtc { get; set; } = DateTime.UtcNow;
    public DateTime? TerminationDateUtc { get; set; }
    
    public bool IsUltimate { get; set; }
    public Guid? ParentOwnershipId { get; set; }
    
    public string? KycReference { get; set; }
    public DateTime? KycVerifiedAtUtc { get; set; }
    
    public bool IsActive { get; set; } = true;
    
    public string OwnershipHash { get; set; } = string.Empty;
    public string LickSignature { get; set; } = string.Empty;
    
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Vault attestation for custody verification.
/// </summary>
public class VaultAttestation
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid CustodialTrustId { get; set; }
    public string AttestationNumber { get; set; } = string.Empty;
    
    public string VaultId { get; set; } = string.Empty;
    public string VaultName { get; set; } = string.Empty;
    public string VaultType { get; set; } = string.Empty;
    
    public string CustodianId { get; set; } = string.Empty;
    public string CustodianName { get; set; } = string.Empty;
    
    public decimal TotalAssetsValue { get; set; }
    public string ValuationCurrency { get; set; } = "EUR";
    
    public DateTime AttestationDateUtc { get; set; } = DateTime.UtcNow;
    public DateTime CutoffDateUtc { get; set; }
    
    public string AttestorId { get; set; } = string.Empty;
    public string AttestorName { get; set; } = string.Empty;
    public string AttestorRole { get; set; } = string.Empty;
    
    public List<VaultAttestationLine> AssetLines { get; set; } = new();
    
    public string Methodology { get; set; } = string.Empty;
    public string Findings { get; set; } = string.Empty;
    public bool HasDiscrepancies { get; set; }
    public string? DiscrepancyDetails { get; set; }
    
    public string MerkleRoot { get; set; } = string.Empty;
    public string AttestationHash { get; set; } = string.Empty;
    public string AttestorSignature { get; set; } = string.Empty;
    
    public bool IsPublished { get; set; }
    public DateTime? PublishedAtUtc { get; set; }
    
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Line item in a vault attestation.
/// </summary>
public class VaultAttestationLine
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid VaultAttestationId { get; set; }
    public string AssetId { get; set; } = string.Empty;
    public string AssetType { get; set; } = string.Empty;
    public string AssetDescription { get; set; } = string.Empty;
    public decimal Quantity { get; set; }
    public string Unit { get; set; } = string.Empty;
    public decimal UnitValue { get; set; }
    public decimal TotalValue { get; set; }
    public string Currency { get; set; } = "EUR";
    public bool IsVerified { get; set; }
    public string? VerificationMethod { get; set; }
    public string LineHash { get; set; } = string.Empty;
}

/// <summary>
/// Rehypothecation control to prevent unauthorized re-pledging.
/// </summary>
public class RehypothecationControl
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid CustodialTrustId { get; set; }
    public Guid? TitleRegistrationId { get; set; }
    public string ControlNumber { get; set; } = string.Empty;
    
    public string AssetId { get; set; } = string.Empty;
    public string AssetDescription { get; set; } = string.Empty;
    
    public string OwnerId { get; set; } = string.Empty;
    public string OwnerName { get; set; } = string.Empty;
    
    public RehypothecationStatus Status { get; set; } = RehypothecationStatus.PROHIBITED;
    
    public bool RehypothecationAllowed { get; set; }
    public decimal? RehypothecationLimit { get; set; }
    public string? RehypothecationCurrency { get; set; }
    public decimal? CurrentRehypothecatedAmount { get; set; }
    
    public string? ConsentReference { get; set; }
    public DateTime? ConsentDateUtc { get; set; }
    public string? ConsentedBy { get; set; }
    
    public List<RehypothecationEvent> Events { get; set; } = new();
    
    public DateTime EffectiveDateUtc { get; set; } = DateTime.UtcNow;
    public DateTime? ExpiryDateUtc { get; set; }
    
    public bool IsActive { get; set; } = true;
    
    public string ControlHash { get; set; } = string.Empty;
    public string LickSignature { get; set; } = string.Empty;
    
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Event related to rehypothecation.
/// </summary>
public class RehypothecationEvent
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid RehypothecationControlId { get; set; }
    public string EventType { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public decimal? Amount { get; set; }
    public string? Currency { get; set; }
    public string? CounterpartyId { get; set; }
    public string? CounterpartyName { get; set; }
    public DateTime EventDateUtc { get; set; } = DateTime.UtcNow;
    public string RecordedBy { get; set; } = string.Empty;
    public string EventHash { get; set; } = string.Empty;
}

// ═══ Domain/PeoplesBankNetwork.cs ═══



/// <summary>
/// People's Bank Network - Network of member banks providing financial services.
/// </summary>
public class PeoplesBankNetwork
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public string Name { get; set; } = "Kore Nation People's Bank Network";
    public string Code { get; set; } = "KNPBN";
    public string LegalEntityId { get; set; } = string.Empty;
    
    public string NetworkCharter { get; set; } = string.Empty;
    public string NetworkCharterHash { get; set; } = string.Empty;
    public int CharterVersion { get; set; } = 1;
    
    public List<NetworkMember> Members { get; set; } = new();
    public List<NetworkService> Services { get; set; } = new();
    public List<NetworkSettlement> Settlements { get; set; } = new();
    public List<NetworkAgreement> Agreements { get; set; } = new();
    
    public decimal TotalNetworkAssets { get; set; }
    public decimal TotalNetworkDeposits { get; set; }
    public string BaseCurrency { get; set; } = "EUR";
    
    public bool IsActive { get; set; } = true;
    public string NetworkDirectorId { get; set; } = string.Empty;
    public string NetworkDirectorName { get; set; } = string.Empty;
    
    public DateTime EstablishedAtUtc { get; set; } = DateTime.UtcNow;
    
    public string CreatedBy { get; set; } = string.Empty;
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Member of the People's Bank Network.
/// </summary>
public class NetworkMember
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid NetworkId { get; set; }
    public string MemberCode { get; set; } = string.Empty;
    
    public PeoplesBankMemberType MemberType { get; set; }
    
    public string InstitutionId { get; set; } = string.Empty;
    public string InstitutionName { get; set; } = string.Empty;
    public string InstitutionType { get; set; } = string.Empty;
    
    public string SwiftCode { get; set; } = string.Empty;
    public string? Bic { get; set; }
    public string Jurisdiction { get; set; } = string.Empty;
    
    public Guid? LicenseId { get; set; }
    public string LicenseNumber { get; set; } = string.Empty;
    
    public decimal? TotalAssets { get; set; }
    public decimal? TotalDeposits { get; set; }
    public string? AssetCurrency { get; set; }
    
    public List<string> ServicesProvided { get; set; } = new();
    public List<string> CurrenciesSupported { get; set; } = new();
    
    public DateTime JoinedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime? SuspendedAtUtc { get; set; }
    public string? SuspensionReason { get; set; }
    public DateTime? TerminatedAtUtc { get; set; }
    public string? TerminationReason { get; set; }
    
    public bool IsActive { get; set; } = true;
    
    public List<MemberContact> Contacts { get; set; } = new();
    public List<MemberAccount> Accounts { get; set; } = new();
    
    public string MemberHash { get; set; } = string.Empty;
    public string LickSignature { get; set; } = string.Empty;
    
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Contact for a network member.
/// </summary>
public class MemberContact
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid MemberId { get; set; }
    public string ContactType { get; set; } = string.Empty;
    public string Name { get; set; } = string.Empty;
    public string Title { get; set; } = string.Empty;
    public string Email { get; set; } = string.Empty;
    public string? Phone { get; set; }
    public bool IsPrimary { get; set; }
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Account held by a network member.
/// </summary>
public class MemberAccount
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid MemberId { get; set; }
    public string AccountType { get; set; } = string.Empty;
    public string AccountNumber { get; set; } = string.Empty;
    public string AccountName { get; set; } = string.Empty;
    public string Currency { get; set; } = "EUR";
    public string? Iban { get; set; }
    public string? SwiftCode { get; set; }
    public string? BranchCode { get; set; }
    public bool IsActive { get; set; } = true;
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Service provided through the network.
/// </summary>
public class NetworkService
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid NetworkId { get; set; }
    public string ServiceCode { get; set; } = string.Empty;
    public string ServiceName { get; set; } = string.Empty;
    
    public string Description { get; set; } = string.Empty;
    public string ServiceType { get; set; } = string.Empty;
    
    public List<string> SupportedCurrencies { get; set; } = new();
    public List<string> SupportedCountries { get; set; } = new();
    
    public decimal? MinimumAmount { get; set; }
    public decimal? MaximumAmount { get; set; }
    public string? AmountCurrency { get; set; }
    
    public string? FeeStructure { get; set; }
    public decimal? FlatFee { get; set; }
    public decimal? PercentageFee { get; set; }
    
    public string? ProcessingTime { get; set; }
    public string? CutoffTime { get; set; }
    
    public bool IsActive { get; set; } = true;
    
    public string ServiceHash { get; set; } = string.Empty;
    
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Settlement between network members.
/// </summary>
public class NetworkSettlement
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid NetworkId { get; set; }
    public string SettlementNumber { get; set; } = string.Empty;
    
    public string SettlementType { get; set; } = string.Empty;
    public string SettlementCycle { get; set; } = string.Empty;
    
    public DateTime SettlementDateUtc { get; set; }
    public DateTime CutoffDateUtc { get; set; }
    
    public List<SettlementPosition> Positions { get; set; } = new();
    public List<SettlementInstruction> Instructions { get; set; } = new();
    
    public decimal TotalGrossValue { get; set; }
    public decimal TotalNetValue { get; set; }
    public string Currency { get; set; } = "EUR";
    
    public string SettlementStatus { get; set; } = "PENDING";
    
    public DateTime? InitiatedAtUtc { get; set; }
    public DateTime? CompletedAtUtc { get; set; }
    public DateTime? FailedAtUtc { get; set; }
    public string? FailureReason { get; set; }
    
    public string SettlementHash { get; set; } = string.Empty;
    public string LickSignature { get; set; } = string.Empty;
    
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Position of a member in a settlement.
/// </summary>
public class SettlementPosition
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid SettlementId { get; set; }
    public Guid MemberId { get; set; }
    public string MemberCode { get; set; } = string.Empty;
    public decimal GrossPayable { get; set; }
    public decimal GrossReceivable { get; set; }
    public decimal NetPosition { get; set; }
    public string Currency { get; set; } = "EUR";
    public bool IsSettled { get; set; }
    public DateTime? SettledAtUtc { get; set; }
    public string PositionHash { get; set; } = string.Empty;
}

/// <summary>
/// Settlement instruction for fund movement.
/// </summary>
public class SettlementInstruction
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid SettlementId { get; set; }
    public string InstructionNumber { get; set; } = string.Empty;
    public Guid PayerMemberId { get; set; }
    public Guid PayeeMemberId { get; set; }
    public decimal Amount { get; set; }
    public string Currency { get; set; } = "EUR";
    public string PaymentMethod { get; set; } = string.Empty;
    public string? PaymentReference { get; set; }
    public string InstructionStatus { get; set; } = "PENDING";
    public DateTime? ExecutedAtUtc { get; set; }
    public string InstructionHash { get; set; } = string.Empty;
}

/// <summary>
/// Agreement between network members.
/// </summary>
public class NetworkAgreement
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid NetworkId { get; set; }
    public string AgreementNumber { get; set; } = string.Empty;
    
    public string AgreementType { get; set; } = string.Empty;
    public string Title { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    
    public List<Guid> PartyMemberIds { get; set; } = new();
    
    public string Terms { get; set; } = string.Empty;
    public string TermsHash { get; set; } = string.Empty;
    
    public DateTime EffectiveDateUtc { get; set; }
    public DateTime? ExpiryDateUtc { get; set; }
    
    public bool IsActive { get; set; } = true;
    public DateTime? TerminatedAtUtc { get; set; }
    public string? TerminationReason { get; set; }
    
    public List<AgreementSignature> Signatures { get; set; } = new();
    
    public string AgreementHash { get; set; } = string.Empty;
    
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Signature on an agreement.
/// </summary>
public class AgreementSignature
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid AgreementId { get; set; }
    public Guid MemberId { get; set; }
    public string SignatoryId { get; set; } = string.Empty;
    public string SignatoryName { get; set; } = string.Empty;
    public string SignatoryTitle { get; set; } = string.Empty;
    public DateTime SignedAtUtc { get; set; } = DateTime.UtcNow;
    public string SignatureHash { get; set; } = string.Empty;
    public string LickSignature { get; set; } = string.Empty;
}

/// <summary>
/// Correspondent banking relationship.
/// </summary>
public class CorrespondentRelationship
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid NetworkId { get; set; }
    public string RelationshipCode { get; set; } = string.Empty;
    
    public Guid PrincipalMemberId { get; set; }
    public Guid CorrespondentMemberId { get; set; }
    
    public string RelationshipType { get; set; } = string.Empty;
    public List<string> ServicesProvided { get; set; } = new();
    public List<string> CurrenciesSupported { get; set; } = new();
    
    public string? NostroAccountNumber { get; set; }
    public string? VostroAccountNumber { get; set; }
    
    public DateTime EffectiveDateUtc { get; set; }
    public DateTime? TerminatedAtUtc { get; set; }
    
    public bool IsActive { get; set; } = true;
    
    public string RelationshipHash { get; set; } = string.Empty;
    public string LickSignature { get; set; } = string.Empty;
    
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}

// ═══ Domain/SovereignDAO.cs ═══



/// <summary>
/// Sovereign DAO Cooperative - Two-chamber governance structure.
/// Implements constitutional governance with Kingdoms and Countries chambers.
/// </summary>
public class SovereignDAO
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public string Name { get; set; } = "Kore Nation Sovereign DAO";
    public string ConstitutionHash { get; set; } = string.Empty;
    public int ConstitutionVersion { get; set; } = 1;
    public DateTime FoundedAtUtc { get; set; } = DateTime.UtcNow;
    public bool IsActive { get; set; } = true;
    
    public List<Chamber> Chambers { get; set; } = new();
    public List<GovernanceProposal> Proposals { get; set; } = new();
    public List<ConstitutionalEvent> ConstitutionalEvents { get; set; } = new();
    public List<EmergencyFramework> EmergencyFrameworks { get; set; } = new();
    
    public string CreatedBy { get; set; } = string.Empty;
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
    public string ModifiedBy { get; set; } = string.Empty;
}

/// <summary>
/// Chamber in the Sovereign DAO - either Kingdom or Country chamber.
/// </summary>
public class Chamber
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid DaoId { get; set; }
    public ChamberType Type { get; set; }
    public string Name { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    
    public int TotalSeats { get; set; }
    public int QuorumThreshold { get; set; }
    public decimal SuperMajorityThreshold { get; set; } = 0.67m;
    
    public List<ChamberMember> Members { get; set; } = new();
    public List<ChamberVote> Votes { get; set; } = new();
    
    public bool IsActive { get; set; } = true;
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Member of a chamber - represents a sovereign entity.
/// </summary>
public class ChamberMember
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid ChamberId { get; set; }
    public string EntityId { get; set; } = string.Empty;
    public string EntityName { get; set; } = string.Empty;
    public string EntityType { get; set; } = string.Empty;
    
    public int VotingWeight { get; set; } = 1;
    public bool HasVetoRight { get; set; }
    public bool IsFoundingMember { get; set; }
    
    public DateTime JoinedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime? SuspendedAtUtc { get; set; }
    public string? SuspensionReason { get; set; }
    public bool IsActive { get; set; } = true;
    
    public string RepresentativeId { get; set; } = string.Empty;
    public string RepresentativeName { get; set; } = string.Empty;
    public string LickSignature { get; set; } = string.Empty;
}

/// <summary>
/// Governance proposal in the DAO.
/// </summary>
public class GovernanceProposal
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid DaoId { get; set; }
    public string ProposalNumber { get; set; } = string.Empty;
    public string Title { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public string FullText { get; set; } = string.Empty;
    public string ProposalHash { get; set; } = string.Empty;
    
    public GovernanceActionType ActionType { get; set; }
    public ProposalStatus Status { get; set; } = ProposalStatus.DRAFT;
    
    public Guid SponsorId { get; set; }
    public string SponsorName { get; set; } = string.Empty;
    public List<Guid> CoSponsorIds { get; set; } = new();
    
    public bool RequiresKingdomApproval { get; set; }
    public bool RequiresCountryApproval { get; set; }
    public bool RequiresSuperMajority { get; set; }
    public bool RequiresUnanimity { get; set; }
    
    public DateTime SubmittedAtUtc { get; set; }
    public DateTime? DeliberationStartUtc { get; set; }
    public DateTime? VotingStartUtc { get; set; }
    public DateTime? VotingEndUtc { get; set; }
    public DateTime? EnactedAtUtc { get; set; }
    public DateTime? ExpiresAtUtc { get; set; }
    
    public List<ChamberVote> Votes { get; set; } = new();
    public List<ProposalAmendment> Amendments { get; set; } = new();
    
    public string? VetoedBy { get; set; }
    public string? VetoReason { get; set; }
    public DateTime? VetoedAtUtc { get; set; }
    
    public string CreatedBy { get; set; } = string.Empty;
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Vote cast in a chamber on a proposal.
/// </summary>
public class ChamberVote
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid ProposalId { get; set; }
    public Guid ChamberId { get; set; }
    public Guid MemberId { get; set; }
    
    public bool IsInFavor { get; set; }
    public bool IsAbstention { get; set; }
    public int VotingWeight { get; set; }
    public string? Comments { get; set; }
    
    public DateTime VotedAtUtc { get; set; } = DateTime.UtcNow;
    public string VoteHash { get; set; } = string.Empty;
    public string LickSignature { get; set; } = string.Empty;
    
    public bool IsVerified { get; set; }
    public DateTime? VerifiedAtUtc { get; set; }
}

/// <summary>
/// Amendment to a governance proposal.
/// </summary>
public class ProposalAmendment
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid ProposalId { get; set; }
    public string AmendmentNumber { get; set; } = string.Empty;
    public string Title { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public string AmendmentText { get; set; } = string.Empty;
    
    public Guid SponsorId { get; set; }
    public ProposalStatus Status { get; set; } = ProposalStatus.DRAFT;
    
    public DateTime SubmittedAtUtc { get; set; }
    public DateTime? ApprovedAtUtc { get; set; }
    public string AmendmentHash { get; set; } = string.Empty;
}

/// <summary>
/// Constitutional event - failure modes are constitutional events.
/// </summary>
public class ConstitutionalEvent
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid DaoId { get; set; }
    public string EventNumber { get; set; } = string.Empty;
    
    public ConstitutionalEventType EventType { get; set; }
    public ConstitutionalInvariant? ViolatedInvariant { get; set; }
    
    public string Description { get; set; } = string.Empty;
    public string Evidence { get; set; } = string.Empty;
    public string EvidenceHash { get; set; } = string.Empty;
    
    public string DetectedBy { get; set; } = string.Empty;
    public DateTime DetectedAtUtc { get; set; } = DateTime.UtcNow;
    
    public string? Resolution { get; set; }
    public DateTime? ResolvedAtUtc { get; set; }
    public string? ResolvedBy { get; set; }
    
    public bool IsActive { get; set; } = true;
    public bool RequiresEmergencyAction { get; set; }
    
    public string EventHash { get; set; } = string.Empty;
    public string? PreviousEventHash { get; set; }
}

/// <summary>
/// Emergency framework for crisis management.
/// </summary>
public class EmergencyFramework
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid DaoId { get; set; }
    public string FrameworkName { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    
    public List<string> TriggerConditions { get; set; } = new();
    public List<string> AuthorizedActions { get; set; } = new();
    public List<string> RequiredApprovers { get; set; } = new();
    
    public int MaxDurationDays { get; set; } = 30;
    public bool RequiresChamberRatification { get; set; } = true;
    public int RatificationDeadlineDays { get; set; } = 7;
    
    public bool IsActive { get; set; }
    public DateTime? ActivatedAtUtc { get; set; }
    public string? ActivatedBy { get; set; }
    public string? ActivationReason { get; set; }
    public DateTime? DeactivatedAtUtc { get; set; }
    
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public string CreatedBy { get; set; } = string.Empty;
}

/// <summary>
/// Oversight appointment made by the DAO.
/// </summary>
public class OversightAppointment
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid DaoId { get; set; }
    public Guid ProposalId { get; set; }
    
    public string Position { get; set; } = string.Empty;
    public string Authority { get; set; } = string.Empty;
    
    public string AppointeeId { get; set; } = string.Empty;
    public string AppointeeName { get; set; } = string.Empty;
    
    public DateTime AppointedAtUtc { get; set; }
    public DateTime TermStartUtc { get; set; }
    public DateTime TermEndUtc { get; set; }
    
    public bool IsActive { get; set; } = true;
    public DateTime? RemovedAtUtc { get; set; }
    public string? RemovalReason { get; set; }
    
    public string AppointmentHash { get; set; } = string.Empty;
    public string LickSignature { get; set; } = string.Empty;
}

// ═══ Domain/SovereignTreasury.cs ═══



/// <summary>
/// Sovereign Treasury - Manages budgets, guarantees, reserve allocations, and systemic insurance fund.
/// Constitutional constraint: Cannot compel Central Bank to issue money.
/// </summary>
public class SovereignTreasury
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public string Name { get; set; } = "Kore Nation Sovereign Treasury";
    public string Code { get; set; } = "KNST";
    public string LegalEntityId { get; set; } = string.Empty;
    
    public decimal TotalBudget { get; set; }
    public decimal AllocatedBudget { get; set; }
    public decimal AvailableBudget { get; set; }
    public string BaseCurrency { get; set; } = "EUR";
    
    public decimal TreasuryCeiling { get; set; }
    public decimal CurrentDebt { get; set; }
    public decimal DebtCeiling { get; set; }
    
    public List<Budget> Budgets { get; set; } = new();
    public List<SovereignGuarantee> Guarantees { get; set; } = new();
    public List<ReserveAllocation> ReserveAllocations { get; set; } = new();
    public List<TreasuryTransaction> Transactions { get; set; } = new();
    
    public bool IsActive { get; set; } = true;
    public string TreasurerSecretaryId { get; set; } = string.Empty;
    public string TreasurerSecretaryName { get; set; } = string.Empty;
    
    public DateTime FiscalYearStart { get; set; }
    public DateTime FiscalYearEnd { get; set; }
    
    public string CreatedBy { get; set; } = string.Empty;
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Budget allocation within the Treasury.
/// </summary>
public class Budget
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid TreasuryId { get; set; }
    public string BudgetCode { get; set; } = string.Empty;
    public string BudgetName { get; set; } = string.Empty;
    
    public BudgetCategory Category { get; set; }
    public string Description { get; set; } = string.Empty;
    
    public decimal AllocatedAmount { get; set; }
    public decimal SpentAmount { get; set; }
    public decimal CommittedAmount { get; set; }
    public decimal AvailableAmount => AllocatedAmount - SpentAmount - CommittedAmount;
    public string Currency { get; set; } = "EUR";
    
    public DateTime FiscalYearStart { get; set; }
    public DateTime FiscalYearEnd { get; set; }
    
    public Guid? ApprovedByProposalId { get; set; }
    public DateTime ApprovedAtUtc { get; set; }
    public string ApprovedBy { get; set; } = string.Empty;
    
    public List<BudgetLineItem> LineItems { get; set; } = new();
    public List<BudgetTransfer> Transfers { get; set; } = new();
    
    public bool IsActive { get; set; } = true;
    public bool IsFrozen { get; set; }
    public string? FreezeReason { get; set; }
    
    public string BudgetHash { get; set; } = string.Empty;
    public string LickSignature { get; set; } = string.Empty;
    
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Line item within a budget.
/// </summary>
public class BudgetLineItem
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid BudgetId { get; set; }
    public string LineItemCode { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public decimal AllocatedAmount { get; set; }
    public decimal SpentAmount { get; set; }
    public string Currency { get; set; } = "EUR";
    public string ResponsibleParty { get; set; } = string.Empty;
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Transfer between budgets.
/// </summary>
public class BudgetTransfer
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid SourceBudgetId { get; set; }
    public Guid DestinationBudgetId { get; set; }
    public decimal Amount { get; set; }
    public string Currency { get; set; } = "EUR";
    public string Justification { get; set; } = string.Empty;
    public string ApprovedBy { get; set; } = string.Empty;
    public DateTime ApprovedAtUtc { get; set; }
    public DateTime ExecutedAtUtc { get; set; }
    public string TransferHash { get; set; } = string.Empty;
}

/// <summary>
/// Sovereign guarantee issued by the Treasury.
/// </summary>
public class SovereignGuarantee
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid TreasuryId { get; set; }
    public string GuaranteeNumber { get; set; } = string.Empty;
    
    public GuaranteeType Type { get; set; }
    public string Description { get; set; } = string.Empty;
    
    public string BeneficiaryId { get; set; } = string.Empty;
    public string BeneficiaryName { get; set; } = string.Empty;
    public string ObligorId { get; set; } = string.Empty;
    public string ObligorName { get; set; } = string.Empty;
    
    public decimal GuaranteeAmount { get; set; }
    public decimal? MaximumLiability { get; set; }
    public decimal CoveragePercentage { get; set; } = 100m;
    public string Currency { get; set; } = "EUR";
    
    public string UnderlyingObligation { get; set; } = string.Empty;
    public string? UnderlyingObligationReference { get; set; }
    
    public DateTime IssuedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime EffectiveDateUtc { get; set; }
    public DateTime ExpiryDateUtc { get; set; }
    
    public bool IsActive { get; set; } = true;
    public bool IsCalled { get; set; }
    public DateTime? CalledAtUtc { get; set; }
    public decimal? CalledAmount { get; set; }
    public decimal? PaidAmount { get; set; }
    public DateTime? PaidAtUtc { get; set; }
    
    public Guid? ApprovedByProposalId { get; set; }
    public string ApprovedBy { get; set; } = string.Empty;
    
    public List<GuaranteeEvent> Events { get; set; } = new();
    
    public string GuaranteeHash { get; set; } = string.Empty;
    public string LickSignature { get; set; } = string.Empty;
    
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Event related to a guarantee.
/// </summary>
public class GuaranteeEvent
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid GuaranteeId { get; set; }
    public string EventType { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public decimal? Amount { get; set; }
    public DateTime EventDateUtc { get; set; } = DateTime.UtcNow;
    public string RecordedBy { get; set; } = string.Empty;
    public string EventHash { get; set; } = string.Empty;
}

/// <summary>
/// Reserve allocation from the Treasury.
/// </summary>
public class ReserveAllocation
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid TreasuryId { get; set; }
    public string AllocationCode { get; set; } = string.Empty;
    
    public string Purpose { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    
    public decimal AllocatedAmount { get; set; }
    public decimal UtilizedAmount { get; set; }
    public decimal AvailableAmount => AllocatedAmount - UtilizedAmount;
    public string Currency { get; set; } = "EUR";
    
    public string DestinationEntityId { get; set; } = string.Empty;
    public string DestinationEntityName { get; set; } = string.Empty;
    
    public DateTime AllocatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime? ExpiresAtUtc { get; set; }
    
    public Guid? ApprovedByProposalId { get; set; }
    public string ApprovedBy { get; set; } = string.Empty;
    
    public bool IsActive { get; set; } = true;
    public bool IsRevoked { get; set; }
    public string? RevocationReason { get; set; }
    
    public string AllocationHash { get; set; } = string.Empty;
    public string LickSignature { get; set; } = string.Empty;
    
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Transaction recorded by the Treasury.
/// </summary>
public class TreasuryTransaction
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid TreasuryId { get; set; }
    public Guid? BudgetId { get; set; }
    public string TransactionReference { get; set; } = string.Empty;
    
    public string TransactionType { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    
    public decimal Amount { get; set; }
    public string Currency { get; set; } = "EUR";
    
    public string CounterpartyId { get; set; } = string.Empty;
    public string CounterpartyName { get; set; } = string.Empty;
    
    public DateTime TransactionDateUtc { get; set; } = DateTime.UtcNow;
    public DateTime ValueDateUtc { get; set; }
    
    public string AuthorizedBy { get; set; } = string.Empty;
    public string ExecutedBy { get; set; } = string.Empty;
    
    public string TransactionHash { get; set; } = string.Empty;
    public string? PreviousTransactionHash { get; set; }
    public string LickSignature { get; set; } = string.Empty;
    
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
}

// ═══ Domain/StandardsAuthority.cs ═══



/// <summary>
/// Standards & Certification Authority - Standards registry, conformity certification, auditor accreditation.
/// </summary>
public class StandardsAuthority
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public string Name { get; set; } = "Kore Nation Standards & Certification Authority";
    public string Code { get; set; } = "KNSCA";
    public string LegalEntityId { get; set; } = string.Empty;
    
    public string DirectorId { get; set; } = string.Empty;
    public string DirectorName { get; set; } = string.Empty;
    
    public List<Standard> Standards { get; set; } = new();
    public List<Certification> Certifications { get; set; } = new();
    public List<AuditorAccreditation> Accreditations { get; set; } = new();
    public List<ConformityAssessment> Assessments { get; set; } = new();
    
    public bool IsActive { get; set; } = true;
    public DateTime EstablishedAtUtc { get; set; } = DateTime.UtcNow;
    
    public string CreatedBy { get; set; } = string.Empty;
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Standard in the standards registry.
/// </summary>
public class Standard
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid StandardsAuthorityId { get; set; }
    public string StandardCode { get; set; } = string.Empty;
    public string StandardName { get; set; } = string.Empty;
    
    public StandardType Type { get; set; }
    public string Version { get; set; } = "1.0";
    
    public string Description { get; set; } = string.Empty;
    public string Scope { get; set; } = string.Empty;
    public string Objectives { get; set; } = string.Empty;
    
    public string FullText { get; set; } = string.Empty;
    public string TextHash { get; set; } = string.Empty;
    
    public List<StandardRequirement> Requirements { get; set; } = new();
    
    public string? ExternalReference { get; set; }
    public string? IsoReference { get; set; }
    public string? BaselReference { get; set; }
    
    public DateTime PublishedAtUtc { get; set; }
    public DateTime EffectiveDateUtc { get; set; }
    public DateTime? SupersededDateUtc { get; set; }
    public Guid? SupersededById { get; set; }
    
    public bool IsMandatory { get; set; }
    public string ApplicableTo { get; set; } = string.Empty;
    
    public bool IsActive { get; set; } = true;
    
    public string StandardHash { get; set; } = string.Empty;
    public string LickSignature { get; set; } = string.Empty;
    
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Requirement within a standard.
/// </summary>
public class StandardRequirement
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid StandardId { get; set; }
    public string RequirementCode { get; set; } = string.Empty;
    public string Title { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public string Criteria { get; set; } = string.Empty;
    public string EvidenceRequired { get; set; } = string.Empty;
    public bool IsMandatory { get; set; } = true;
    public int SortOrder { get; set; }
    public string RequirementHash { get; set; } = string.Empty;
}

/// <summary>
/// Certification issued by the Standards Authority.
/// </summary>
public class Certification
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid StandardsAuthorityId { get; set; }
    public Guid StandardId { get; set; }
    public string CertificationNumber { get; set; } = string.Empty;
    
    public CertificationStatus Status { get; set; } = CertificationStatus.PENDING;
    
    public string CertifiedEntityId { get; set; } = string.Empty;
    public string CertifiedEntityName { get; set; } = string.Empty;
    public string CertifiedEntityType { get; set; } = string.Empty;
    
    public string Scope { get; set; } = string.Empty;
    
    public DateTime ApplicationDateUtc { get; set; }
    public DateTime? AssessmentDateUtc { get; set; }
    public DateTime? CertificationDateUtc { get; set; }
    public DateTime? ExpiryDateUtc { get; set; }
    
    public Guid? AssessmentId { get; set; }
    public string AssessorId { get; set; } = string.Empty;
    public string AssessorName { get; set; } = string.Empty;
    
    public List<CertificationCondition> Conditions { get; set; } = new();
    public List<CertificationAudit> Audits { get; set; } = new();
    
    public DateTime? SuspendedAtUtc { get; set; }
    public string? SuspensionReason { get; set; }
    public DateTime? RevokedAtUtc { get; set; }
    public string? RevocationReason { get; set; }
    
    public string CertificationHash { get; set; } = string.Empty;
    public string LickSignature { get; set; } = string.Empty;
    
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Condition attached to a certification.
/// </summary>
public class CertificationCondition
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid CertificationId { get; set; }
    public string ConditionCode { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public DateTime? DeadlineUtc { get; set; }
    public bool IsMet { get; set; }
    public DateTime? MetAtUtc { get; set; }
    public string? Evidence { get; set; }
}

/// <summary>
/// Surveillance audit of a certification.
/// </summary>
public class CertificationAudit
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid CertificationId { get; set; }
    public string AuditType { get; set; } = string.Empty;
    public DateTime AuditDateUtc { get; set; }
    public string AuditorId { get; set; } = string.Empty;
    public string AuditorName { get; set; } = string.Empty;
    public string Findings { get; set; } = string.Empty;
    public string Conclusion { get; set; } = string.Empty;
    public bool CertificationMaintained { get; set; }
    public string AuditHash { get; set; } = string.Empty;
}

/// <summary>
/// Auditor accreditation by the Standards Authority.
/// </summary>
public class AuditorAccreditation
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid StandardsAuthorityId { get; set; }
    public string AccreditationNumber { get; set; } = string.Empty;
    
    public string AuditorId { get; set; } = string.Empty;
    public string AuditorName { get; set; } = string.Empty;
    public string AuditorType { get; set; } = string.Empty;
    public string Organization { get; set; } = string.Empty;
    
    public List<Guid> AccreditedForStandards { get; set; } = new();
    public List<string> Qualifications { get; set; } = new();
    public List<string> Competencies { get; set; } = new();
    
    public DateTime ApplicationDateUtc { get; set; }
    public DateTime? AccreditedDateUtc { get; set; }
    public DateTime? ExpiryDateUtc { get; set; }
    
    public CertificationStatus Status { get; set; } = CertificationStatus.PENDING;
    
    public List<AccreditationReview> Reviews { get; set; } = new();
    
    public DateTime? SuspendedAtUtc { get; set; }
    public string? SuspensionReason { get; set; }
    public DateTime? RevokedAtUtc { get; set; }
    public string? RevocationReason { get; set; }
    
    public string AccreditationHash { get; set; } = string.Empty;
    public string LickSignature { get; set; } = string.Empty;
    
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Review of an auditor accreditation.
/// </summary>
public class AccreditationReview
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid AccreditationId { get; set; }
    public string ReviewType { get; set; } = string.Empty;
    public DateTime ReviewDateUtc { get; set; }
    public string ReviewerId { get; set; } = string.Empty;
    public string ReviewerName { get; set; } = string.Empty;
    public string Findings { get; set; } = string.Empty;
    public string Recommendation { get; set; } = string.Empty;
    public CertificationStatus RecommendedStatus { get; set; }
    public string ReviewHash { get; set; } = string.Empty;
}

/// <summary>
/// Conformity assessment conducted by an accredited auditor.
/// </summary>
public class ConformityAssessment
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid StandardsAuthorityId { get; set; }
    public Guid StandardId { get; set; }
    public Guid? CertificationId { get; set; }
    public string AssessmentNumber { get; set; } = string.Empty;
    
    public string AssessedEntityId { get; set; } = string.Empty;
    public string AssessedEntityName { get; set; } = string.Empty;
    
    public string AssessorId { get; set; } = string.Empty;
    public string AssessorName { get; set; } = string.Empty;
    public Guid? AssessorAccreditationId { get; set; }
    
    public DateTime AssessmentDateUtc { get; set; }
    public string Scope { get; set; } = string.Empty;
    public string Methodology { get; set; } = string.Empty;
    
    public List<RequirementAssessment> RequirementAssessments { get; set; } = new();
    
    public string OverallConclusion { get; set; } = string.Empty;
    public bool IsConformant { get; set; }
    public List<string> NonConformities { get; set; } = new();
    public List<string> Observations { get; set; } = new();
    
    public string AssessmentHash { get; set; } = string.Empty;
    public string LickSignature { get; set; } = string.Empty;
    
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Assessment of a specific requirement.
/// </summary>
public class RequirementAssessment
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid ConformityAssessmentId { get; set; }
    public Guid RequirementId { get; set; }
    public string RequirementCode { get; set; } = string.Empty;
    public bool IsConformant { get; set; }
    public string Evidence { get; set; } = string.Empty;
    public string? NonConformityDetails { get; set; }
    public string? CorrectiveAction { get; set; }
    public string AssessmentHash { get; set; } = string.Empty;
}

// ═══ Domain/SystemicInsuranceFund.cs ═══



/// <summary>
/// Systemic Insurance Fund - Default waterfalls, coverage rules, payout automation.
/// Provides deposit insurance, settlement guarantees, and resolution funding.
/// </summary>
public class SystemicInsuranceFund
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public string Name { get; set; } = "Kore Nation Systemic Insurance Fund";
    public string Code { get; set; } = "KNSIF";
    public string LegalEntityId { get; set; } = string.Empty;
    
    public decimal TotalFundValue { get; set; }
    public decimal AvailableFundValue { get; set; }
    public decimal CommittedFundValue { get; set; }
    public decimal PaidOutValue { get; set; }
    public string BaseCurrency { get; set; } = "EUR";
    
    public decimal TargetFundRatio { get; set; } = 0.02m;
    public decimal CurrentFundRatio { get; set; }
    public decimal MinimumFundRatio { get; set; } = 0.01m;
    
    public List<InsuranceCoverage> Coverages { get; set; } = new();
    public List<InsuranceContribution> Contributions { get; set; } = new();
    public List<InsuranceClaim> Claims { get; set; } = new();
    public List<DefaultWaterfall> Waterfalls { get; set; } = new();
    
    public bool IsActive { get; set; } = true;
    public string DirectorId { get; set; } = string.Empty;
    public string DirectorName { get; set; } = string.Empty;
    
    public DateTime EstablishedAtUtc { get; set; } = DateTime.UtcNow;
    
    public string CreatedBy { get; set; } = string.Empty;
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Insurance coverage provided by the fund.
/// </summary>
public class InsuranceCoverage
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid InsuranceFundId { get; set; }
    public string CoverageCode { get; set; } = string.Empty;
    public string CoverageName { get; set; } = string.Empty;
    
    public InsuranceCoverageType Type { get; set; }
    public string Description { get; set; } = string.Empty;
    
    public decimal MaximumCoveragePerEntity { get; set; }
    public decimal MaximumCoveragePerEvent { get; set; }
    public decimal AggregateLimit { get; set; }
    public string Currency { get; set; } = "EUR";
    
    public decimal? Deductible { get; set; }
    public decimal? CoInsurancePercentage { get; set; }
    
    public List<string> EligibleEntities { get; set; } = new();
    public List<string> ExcludedEvents { get; set; } = new();
    public List<CoverageCondition> Conditions { get; set; } = new();
    
    public DateTime EffectiveDateUtc { get; set; }
    public DateTime? ExpiryDateUtc { get; set; }
    
    public bool IsActive { get; set; } = true;
    
    public string CoverageHash { get; set; } = string.Empty;
    public string LickSignature { get; set; } = string.Empty;
    
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Condition for coverage eligibility.
/// </summary>
public class CoverageCondition
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid CoverageId { get; set; }
    public string ConditionCode { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public string Requirement { get; set; } = string.Empty;
    public bool IsMandatory { get; set; } = true;
}

/// <summary>
/// Contribution to the insurance fund.
/// </summary>
public class InsuranceContribution
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid InsuranceFundId { get; set; }
    public string ContributionNumber { get; set; } = string.Empty;
    
    public string ContributorId { get; set; } = string.Empty;
    public string ContributorName { get; set; } = string.Empty;
    public string ContributorType { get; set; } = string.Empty;
    
    public decimal Amount { get; set; }
    public string Currency { get; set; } = "EUR";
    
    public string ContributionType { get; set; } = string.Empty;
    public string ContributionPeriod { get; set; } = string.Empty;
    
    public decimal? RiskBasedPremium { get; set; }
    public decimal? FlatPremium { get; set; }
    public string? RiskCategory { get; set; }
    
    public DateTime DueDateUtc { get; set; }
    public DateTime? PaidAtUtc { get; set; }
    public bool IsPaid { get; set; }
    
    public string? PaymentReference { get; set; }
    
    public string ContributionHash { get; set; } = string.Empty;
    public string LickSignature { get; set; } = string.Empty;
    
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Insurance claim against the fund.
/// </summary>
public class InsuranceClaim
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid InsuranceFundId { get; set; }
    public Guid CoverageId { get; set; }
    public string ClaimNumber { get; set; } = string.Empty;
    
    public string ClaimantId { get; set; } = string.Empty;
    public string ClaimantName { get; set; } = string.Empty;
    public string ClaimantType { get; set; } = string.Empty;
    
    public InsuranceCoverageType CoverageType { get; set; }
    public string EventDescription { get; set; } = string.Empty;
    public DateTime EventDateUtc { get; set; }
    
    public decimal ClaimedAmount { get; set; }
    public decimal? ApprovedAmount { get; set; }
    public decimal? PaidAmount { get; set; }
    public string Currency { get; set; } = "EUR";
    
    public string ClaimStatus { get; set; } = "FILED";
    
    public DateTime FiledAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime? AcknowledgedAtUtc { get; set; }
    public DateTime? AssessedAtUtc { get; set; }
    public DateTime? ApprovedAtUtc { get; set; }
    public DateTime? PaidAtUtc { get; set; }
    public DateTime? RejectedAtUtc { get; set; }
    
    public string? AssessorId { get; set; }
    public string? AssessorName { get; set; }
    public string? AssessmentNotes { get; set; }
    
    public string? RejectionReason { get; set; }
    
    public List<ClaimDocument> Documents { get; set; } = new();
    public List<ClaimPayment> Payments { get; set; } = new();
    
    public Guid? WaterfallId { get; set; }
    
    public string ClaimHash { get; set; } = string.Empty;
    public string LickSignature { get; set; } = string.Empty;
    
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Document supporting a claim.
/// </summary>
public class ClaimDocument
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid ClaimId { get; set; }
    public string DocumentType { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public string StorageReference { get; set; } = string.Empty;
    public string DocumentHash { get; set; } = string.Empty;
    public DateTime UploadedAtUtc { get; set; } = DateTime.UtcNow;
    public string UploadedBy { get; set; } = string.Empty;
}

/// <summary>
/// Payment made for a claim.
/// </summary>
public class ClaimPayment
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid ClaimId { get; set; }
    public string PaymentNumber { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Currency { get; set; } = "EUR";
    public string PaymentMethod { get; set; } = string.Empty;
    public string PaymentReference { get; set; } = string.Empty;
    public DateTime PaidAtUtc { get; set; } = DateTime.UtcNow;
    public string PaidBy { get; set; } = string.Empty;
    public WaterfallTier? FundedFromTier { get; set; }
    public string PaymentHash { get; set; } = string.Empty;
}

/// <summary>
/// Default waterfall for loss absorption.
/// </summary>
public class DefaultWaterfall
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid InsuranceFundId { get; set; }
    public string WaterfallCode { get; set; } = string.Empty;
    public string WaterfallName { get; set; } = string.Empty;
    
    public string Description { get; set; } = string.Empty;
    public string ApplicableTo { get; set; } = string.Empty;
    
    public List<WaterfallTierConfig> Tiers { get; set; } = new();
    
    public DateTime EffectiveDateUtc { get; set; }
    public DateTime? SupersededDateUtc { get; set; }
    
    public bool IsActive { get; set; } = true;
    
    public string WaterfallHash { get; set; } = string.Empty;
    public string LickSignature { get; set; } = string.Empty;
    
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Configuration for a tier in the waterfall.
/// </summary>
public class WaterfallTierConfig
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid WaterfallId { get; set; }
    public WaterfallTier Tier { get; set; }
    public int TierOrder { get; set; }
    public string TierName { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    
    public decimal? MaximumAbsorption { get; set; }
    public decimal? AbsorptionPercentage { get; set; }
    public string? Currency { get; set; }
    
    public string FundingSource { get; set; } = string.Empty;
    public string? FundingSourceId { get; set; }
    
    public bool RequiresApproval { get; set; }
    public string? ApprovalAuthority { get; set; }
    
    public string TierHash { get; set; } = string.Empty;
}

/// <summary>
/// Execution of a waterfall for a specific event.
/// </summary>
public class WaterfallExecution
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid WaterfallId { get; set; }
    public Guid? ClaimId { get; set; }
    public Guid? ResolutionActionId { get; set; }
    public string ExecutionNumber { get; set; } = string.Empty;
    
    public string TriggerEvent { get; set; } = string.Empty;
    public string TriggerEntityId { get; set; } = string.Empty;
    public string TriggerEntityName { get; set; } = string.Empty;
    
    public decimal TotalLoss { get; set; }
    public string Currency { get; set; } = "EUR";
    
    public List<WaterfallTierExecution> TierExecutions { get; set; } = new();
    
    public decimal TotalAbsorbed { get; set; }
    public decimal? Shortfall { get; set; }
    
    public DateTime InitiatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime? CompletedAtUtc { get; set; }
    
    public string InitiatedBy { get; set; } = string.Empty;
    
    public string ExecutionHash { get; set; } = string.Empty;
    public string LickSignature { get; set; } = string.Empty;
    
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Execution of a specific tier in the waterfall.
/// </summary>
public class WaterfallTierExecution
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid WaterfallExecutionId { get; set; }
    public WaterfallTier Tier { get; set; }
    public int TierOrder { get; set; }
    
    public decimal LossToAbsorb { get; set; }
    public decimal AbsorbedAmount { get; set; }
    public decimal? RemainingLoss { get; set; }
    public string Currency { get; set; } = "EUR";
    
    public bool IsApproved { get; set; }
    public string? ApprovedBy { get; set; }
    public DateTime? ApprovedAtUtc { get; set; }
    
    public DateTime ExecutedAtUtc { get; set; } = DateTime.UtcNow;
    
    public string TierExecutionHash { get; set; } = string.Empty;
}

/// <summary>
/// Payout automation rule.
/// </summary>
public class PayoutAutomationRule
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid InsuranceFundId { get; set; }
    public string RuleCode { get; set; } = string.Empty;
    public string RuleName { get; set; } = string.Empty;
    
    public InsuranceCoverageType CoverageType { get; set; }
    public string Description { get; set; } = string.Empty;
    
    public decimal? AutoApprovalThreshold { get; set; }
    public string? Currency { get; set; }
    
    public int? MaxProcessingDays { get; set; }
    public bool RequiresDualApproval { get; set; }
    
    public string TriggerConditions { get; set; } = string.Empty;
    public string PayoutCalculation { get; set; } = string.Empty;
    
    public bool IsActive { get; set; } = true;
    
    public string RuleHash { get; set; } = string.Empty;
    public string LickSignature { get; set; } = string.Empty;
    
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}
