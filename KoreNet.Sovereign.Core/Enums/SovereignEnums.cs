namespace KoreNet.Sovereign.Core.Enums;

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
