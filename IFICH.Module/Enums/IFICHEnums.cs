using System;

namespace IFICH.Module.Enums
{
    /// <summary>
    /// IFICH Recognition States - The canonical states for financial event recognition.
    /// No financial event is legally or economically real unless it reaches PUBLISHED state.
    /// </summary>
    public enum RecognitionState
    {
        /// <summary>
        /// Event submitted but not yet validated
        /// </summary>
        SUBMITTED = 0,

        /// <summary>
        /// Event validated against schema and business rules
        /// </summary>
        VALIDATED = 1,

        /// <summary>
        /// Event acknowledged by IFICH
        /// </summary>
        ACKNOWLEDGED = 2,

        /// <summary>
        /// Event recognized as economically real
        /// </summary>
        RECOGNIZED = 3,

        /// <summary>
        /// Event promoted to legal settlement status
        /// </summary>
        PROMOTED = 4,

        /// <summary>
        /// Event finalized with settlement finality
        /// </summary>
        FINALIZED = 5,

        /// <summary>
        /// Event published to the truth registry - TERMINAL STATE
        /// This is the only state where a financial event is legally and economically real
        /// </summary>
        PUBLISHED = 6,

        /// <summary>
        /// Event rejected - TERMINAL STATE
        /// </summary>
        REJECTED = 7,

        /// <summary>
        /// Event quarantined for investigation
        /// </summary>
        QUARANTINED = 8,

        /// <summary>
        /// Event disputed - requires arbitration
        /// </summary>
        DISPUTED = 9
    }

    /// <summary>
    /// IFICH Event Types - Categories of financial events that IFICH clears
    /// </summary>
    public enum IFICHEventType
    {
        /// <summary>
        /// Credit transfer between accounts
        /// </summary>
        CREDIT_TRANSFER = 0,

        /// <summary>
        /// Debit transfer from account
        /// </summary>
        DEBIT_TRANSFER = 1,

        /// <summary>
        /// Settlement between institutions
        /// </summary>
        SETTLEMENT = 2,

        /// <summary>
        /// Netting operation
        /// </summary>
        NETTING = 3,

        /// <summary>
        /// Liquidity provision
        /// </summary>
        LIQUIDITY_PROVISION = 4,

        /// <summary>
        /// Liquidity withdrawal
        /// </summary>
        LIQUIDITY_WITHDRAWAL = 5,

        /// <summary>
        /// Capital adjustment
        /// </summary>
        CAPITAL_ADJUSTMENT = 6,

        /// <summary>
        /// Guarantee issuance
        /// </summary>
        GUARANTEE_ISSUANCE = 7,

        /// <summary>
        /// Guarantee claim
        /// </summary>
        GUARANTEE_CLAIM = 8,

        /// <summary>
        /// Risk transfer
        /// </summary>
        RISK_TRANSFER = 9,

        /// <summary>
        /// Identity attestation
        /// </summary>
        IDENTITY_ATTESTATION = 10,

        /// <summary>
        /// Message notarisation
        /// </summary>
        MESSAGE_NOTARISATION = 11,

        /// <summary>
        /// Evidence registration
        /// </summary>
        EVIDENCE_REGISTRATION = 12,

        /// <summary>
        /// Reconciliation event
        /// </summary>
        RECONCILIATION = 13,

        /// <summary>
        /// Dispute filing
        /// </summary>
        DISPUTE_FILING = 14,

        /// <summary>
        /// Arbitration ruling
        /// </summary>
        ARBITRATION_RULING = 15
    }

    /// <summary>
    /// IFICH Participant Types - Categories of institutions that interact with IFICH
    /// </summary>
    public enum ParticipantType
    {
        /// <summary>
        /// Central Bank - Regulator and lender of last resort
        /// </summary>
        CENTRAL_BANK = 0,

        /// <summary>
        /// Sovereign Treasury - Government treasury operations
        /// </summary>
        SOVEREIGN_TREASURY = 1,

        /// <summary>
        /// Sovereign Bank - Primary sovereign banking institution
        /// </summary>
        SOVEREIGN_BANK = 2,

        /// <summary>
        /// People's Bank - Community banking network
        /// </summary>
        PEOPLES_BANK = 3,

        /// <summary>
        /// Commercial Bank - External commercial banks
        /// </summary>
        COMMERCIAL_BANK = 4,

        /// <summary>
        /// Market Participant - Trading and market entities
        /// </summary>
        MARKET_PARTICIPANT = 5,

        /// <summary>
        /// Audit Authority - Independent audit institution
        /// </summary>
        AUDIT_AUTHORITY = 6,

        /// <summary>
        /// Arbitration Court - Dispute resolution authority
        /// </summary>
        ARBITRATION_COURT = 7,

        /// <summary>
        /// Repository - Central securities depository
        /// </summary>
        REPOSITORY = 8,

        /// <summary>
        /// Insurance Fund - Systemic insurance provider
        /// </summary>
        INSURANCE_FUND = 9
    }

    /// <summary>
    /// IFICH Violation Types - Categories of violations detected by Sentinel
    /// </summary>
    public enum IFICHViolationType
    {
        /// <summary>
        /// Attempted recognition bypass - trying to settle without IFICH
        /// </summary>
        RECOGNITION_BYPASS = 0,

        /// <summary>
        /// Settlement without IFICH finality
        /// </summary>
        SETTLEMENT_WITHOUT_FINALITY = 1,

        /// <summary>
        /// Message tampering detected
        /// </summary>
        MESSAGE_TAMPERING = 2,

        /// <summary>
        /// Evidence registry gap
        /// </summary>
        EVIDENCE_GAP = 3,

        /// <summary>
        /// Netting inconsistency
        /// </summary>
        NETTING_INCONSISTENCY = 4,

        /// <summary>
        /// Liquidity routing conflict
        /// </summary>
        LIQUIDITY_ROUTING_CONFLICT = 5,

        /// <summary>
        /// External bank divergence
        /// </summary>
        EXTERNAL_BANK_DIVERGENCE = 6,

        /// <summary>
        /// Self-settlement attempt
        /// </summary>
        SELF_SETTLEMENT = 7,

        /// <summary>
        /// Self-recognition attempt
        /// </summary>
        SELF_RECOGNITION = 8,

        /// <summary>
        /// Self-certification attempt
        /// </summary>
        SELF_CERTIFICATION = 9,

        /// <summary>
        /// Self-publication attempt
        /// </summary>
        SELF_PUBLICATION = 10,

        /// <summary>
        /// Unauthorized state transition
        /// </summary>
        UNAUTHORIZED_TRANSITION = 11,

        /// <summary>
        /// Hash chain break
        /// </summary>
        HASH_CHAIN_BREAK = 12,

        /// <summary>
        /// Signature verification failure
        /// </summary>
        SIGNATURE_FAILURE = 13,

        /// <summary>
        /// SLA breach
        /// </summary>
        SLA_BREACH = 14,

        /// <summary>
        /// Governance override attempt
        /// </summary>
        GOVERNANCE_OVERRIDE = 15
    }

    /// <summary>
    /// IFICH Netting Types - Categories of netting operations
    /// </summary>
    public enum NettingType
    {
        /// <summary>
        /// Bilateral netting between two parties
        /// </summary>
        BILATERAL = 0,

        /// <summary>
        /// Multilateral netting across multiple parties
        /// </summary>
        MULTILATERAL = 1,

        /// <summary>
        /// Continuous linked settlement
        /// </summary>
        CLS = 2,

        /// <summary>
        /// Real-time gross settlement
        /// </summary>
        RTGS = 3,

        /// <summary>
        /// Deferred net settlement
        /// </summary>
        DNS = 4
    }

    /// <summary>
    /// IFICH Evidence Types - Categories of evidence in the truth registry
    /// </summary>
    public enum EvidenceType
    {
        /// <summary>
        /// Transaction evidence
        /// </summary>
        TRANSACTION = 0,

        /// <summary>
        /// Message evidence (MT103, PACS.008, etc.)
        /// </summary>
        MESSAGE = 1,

        /// <summary>
        /// Receipt evidence
        /// </summary>
        RECEIPT = 2,

        /// <summary>
        /// Attestation evidence
        /// </summary>
        ATTESTATION = 3,

        /// <summary>
        /// Audit trail evidence
        /// </summary>
        AUDIT_TRAIL = 4,

        /// <summary>
        /// State transition evidence
        /// </summary>
        STATE_TRANSITION = 5,

        /// <summary>
        /// Reconciliation evidence
        /// </summary>
        RECONCILIATION = 6,

        /// <summary>
        /// Dispute evidence
        /// </summary>
        DISPUTE = 7,

        /// <summary>
        /// Ruling evidence
        /// </summary>
        RULING = 8,

        /// <summary>
        /// Compliance certificate
        /// </summary>
        COMPLIANCE_CERTIFICATE = 9
    }

    /// <summary>
    /// IFICH Risk Categories - Categories of risk tracked by Capital & Risk Interface
    /// </summary>
    public enum RiskCategory
    {
        /// <summary>
        /// Credit risk
        /// </summary>
        CREDIT = 0,

        /// <summary>
        /// Liquidity risk
        /// </summary>
        LIQUIDITY = 1,

        /// <summary>
        /// Operational risk
        /// </summary>
        OPERATIONAL = 2,

        /// <summary>
        /// Settlement risk
        /// </summary>
        SETTLEMENT = 3,

        /// <summary>
        /// Systemic risk
        /// </summary>
        SYSTEMIC = 4,

        /// <summary>
        /// Counterparty risk
        /// </summary>
        COUNTERPARTY = 5,

        /// <summary>
        /// Market risk
        /// </summary>
        MARKET = 6,

        /// <summary>
        /// Legal risk
        /// </summary>
        LEGAL = 7
    }

    /// <summary>
    /// IFICH Escalation Tiers - Escalation levels for violations
    /// </summary>
    public enum EscalationTier
    {
        /// <summary>
        /// Tier 0 - Observation only
        /// </summary>
        OBSERVATION = 0,

        /// <summary>
        /// Tier 1 - Technical inquiry
        /// </summary>
        TECHNICAL_INQUIRY = 1,

        /// <summary>
        /// Tier 2 - Operations escalation
        /// </summary>
        OPERATIONS_ESCALATION = 2,

        /// <summary>
        /// Tier 3 - Compliance notice
        /// </summary>
        COMPLIANCE_NOTICE = 3,

        /// <summary>
        /// Tier 4 - Executive notice
        /// </summary>
        EXECUTIVE_NOTICE = 4,

        /// <summary>
        /// Tier 5 - Regulatory readiness (requires human gate)
        /// </summary>
        REGULATORY_READINESS = 5,

        /// <summary>
        /// Tier 6 - Regulatory submission
        /// </summary>
        REGULATORY_SUBMISSION = 6
    }

    /// <summary>
    /// IFICH Guarantee Status - Status of a guarantee in the system
    /// </summary>
    public enum GuaranteeStatus
    {
        /// <summary>
        /// Guarantee is active and available for claims
        /// </summary>
        ACTIVE = 0,

        /// <summary>
        /// Guarantee has been partially claimed
        /// </summary>
        PARTIALLY_CLAIMED = 1,

        /// <summary>
        /// Guarantee has been fully claimed
        /// </summary>
        FULLY_CLAIMED = 2,

        /// <summary>
        /// Guarantee has been revoked
        /// </summary>
        REVOKED = 3,

        /// <summary>
        /// Guarantee has expired
        /// </summary>
        EXPIRED = 4
    }
}
