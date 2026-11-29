using System;
using System.Collections.Generic;
using System.Security.Cryptography;

namespace Common.Fabric.SettlementTruth
{
    /// <summary>
    /// GLOBAL SETTLEMENT TRUTH SYSTEM - Models
    /// Version: 7.7.7
    /// 
    /// Settlement truth is state-driven, not calendar-driven.
    /// Once proven, delay becomes institutional liability.
    /// Economic reality > UI state.
    /// </summary>

    #region Enums

    public enum SettlementStatus
    {
        UNKNOWN = 0,
        PENDING_PROOF = 1,
        CREDIT_PROVEN = 2,
        LIQUIDITY_PROVEN = 3,
        SETTLEMENT_PROVEN = 4,
        LEDGER_IMPAIRED = 5,
        ESCALATED = 6,
        RESOLVED = 7,
        // New values appended after original members to preserve ordinals
        SETTLED = 8,
        FAILED = 9
    }

    public enum ProofSource
    {
        BANK_RAIL,
        OPEN_BANKING,
        SWIFT,
        RTGS,
        SEPA,
        FEDWIRE,
        CHIPS,
        TARGET2,
        CHAPS,
        SAMOS
    }

    /// <summary>
    /// Ledger state progression: UNKNOWN → PENDING → POSTED → VISIBLE → SETTLED → AVAILABLE → SPENDABLE.
    /// Terminal states: FAILED, IMPAIRED, BLOCKED.
    /// Explicit integer values assigned to support ordinal comparisons (e.g. state &lt; LedgerState.AVAILABLE).
    /// Do NOT reorder or insert values without reviewing all ordinal comparisons in the codebase.
    /// </summary>
    public enum LedgerState
    {
        UNKNOWN = 0,
        PENDING = 1,
        POSTED = 2,
        VISIBLE = 3,
        SETTLED = 4,
        AVAILABLE = 5,
        SPENDABLE = 6,
        FAILED = 100,
        IMPAIRED = 101,
        BLOCKED = 102
    }

    public enum RegulatorType
    {
        FSCA,           // South Africa - Financial Sector Conduct Authority
        SARB,           // South Africa - South African Reserve Bank
        SARB_FSCA,      // South Africa - Both
        OCC,            // US - Office of the Comptroller of the Currency
        FED,            // US - Federal Reserve
        OCC_FED,        // US - Both
        BAFIN,          // Germany - Federal Financial Supervisory Authority
        ECB,            // EU - European Central Bank
        FCA,            // UK - Financial Conduct Authority
        PRA,            // UK - Prudential Regulation Authority
        FCA_PRA,        // UK - Both
        BIS,            // Bank for International Settlements
        FATF            // Financial Action Task Force
    }

    public enum EscalationTier
    {
        OBSERVATION = 0,
        TECHNICAL_NUDGE = 1,
        OPERATIONS_ESCALATION = 2,
        COMPLIANCE_NOTICE = 3,
        EXECUTIVE_NOTICE = 4,
        REGULATORY_READINESS = 5
    }

    public enum LegalNoticeType
    {
        FORMAL_NOTICE_OF_LEDGER_IMPAIRMENT,
        COMPLIANCE_DEMAND,
        REGULATORY_ESCALATION_NOTICE,
        TREASURY_BYPASS_NOTIFICATION,
        CREDIT_LINE_GOVERNANCE_NOTICE
    }

    public enum TreasuryBypassMode
    {
        DISABLED,
        STANDBY,
        ACTIVE,
        EXECUTED
    }

    public enum CreditLineGovernanceAction
    {
        ALLOW,
        BLOCK_LONG_TERM,
        BRIDGE_ONLY,
        AUTO_CANCEL_ON_POSTING
    }

    #endregion

    #region Bank & Regulator Profiles (Section 2)

    public class BankRegulatorProfile
    {
        public string BankCode { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
        public string SwiftCode { get; set; } = string.Empty;
        public string Country { get; set; } = string.Empty;
        public List<ProofSource> SupportedRails { get; set; } = new();
        public bool OpenBankingEnabled { get; set; }
        public string OpenBankingCapability { get; set; } = "full"; // full, limited, none
        public int PostingSlaMinutes { get; set; }
        public RegulatorType PrimaryRegulator { get; set; }
        public RegulatorType? SecondaryRegulator { get; set; }
        public string LegalNoticeJurisdiction { get; set; } = string.Empty;
        public string CommonFailurePattern { get; set; } = string.Empty;
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
        public string LickSignature { get; set; } = string.Empty;
    }

    public class BankRegulatorProfileRegistry
    {
        public Dictionary<string, BankRegulatorProfile> Banks { get; set; } = new();
        public DateTime LastUpdated { get; set; } = DateTime.UtcNow;
        public string Version { get; set; } = "7.7.7";
    }

    #endregion

    #region Proof Acceptance Engine (Section 3)

    public class ProofOfCredit
    {
        public string ProofId { get; set; } = $"POC-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}".Substring(0, 40);
        public ProofSource Source { get; set; }
        public DateTime Timestamp { get; set; }
        public decimal BalanceDelta { get; set; }
        public string AccountId { get; set; } = string.Empty;
        public string AccountOwnerConfirmed { get; set; } = string.Empty;
        public string UETR { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string RawPayload { get; set; } = string.Empty;
        public string PayloadHash { get; set; } = string.Empty;
        public bool IsValid { get; set; }
        public string ValidationReason { get; set; } = string.Empty;
        public DateTime ValidatedAt { get; set; }
        public string LickSignature { get; set; } = string.Empty;
    }

    public class ProofOfLiquidityUse
    {
        public string ProofId { get; set; } = $"POLU-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}".Substring(0, 40);
        public ProofSource Source { get; set; }
        public DateTime Timestamp { get; set; }
        public LiquidityUseType UseType { get; set; }
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string AccountId { get; set; } = string.Empty;
        public string TransactionReference { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public bool IsValid { get; set; }
        public string ValidationReason { get; set; } = string.Empty;
        public DateTime ValidatedAt { get; set; }
        public string LickSignature { get; set; } = string.Empty;
    }

    public enum LiquidityUseType
    {
        OUTBOUND_PAYMENT_EXECUTED,
        DEBIT_CAPABILITY_TEST_SUCCESS,
        BALANCE_DECREASE_AFTER_CREDIT
    }

    public class ProofCorrelation
    {
        public string CorrelationId { get; set; } = $"CORR-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}".Substring(0, 40);
        public string ProofOfCreditId { get; set; } = string.Empty;
        public string ProofOfLiquidityUseId { get; set; } = string.Empty;
        public int CorrelationScore { get; set; } // Minimum 2 required
        public List<CorrelationFactor> MatchedFactors { get; set; } = new();
        public bool IsCorrelated { get; set; }
        public DateTime CorrelatedAt { get; set; }
        public string LickSignature { get; set; } = string.Empty;
    }

    public class CorrelationFactor
    {
        public string FactorType { get; set; } = string.Empty; // temporal_proximity, balance_delta_match, koreid_linkage, treasury_confirmation
        public string FactorValue { get; set; } = string.Empty;
        public bool Matched { get; set; }
        public string MatchDetails { get; set; } = string.Empty;
    }

    public class ProofAcceptanceResult
    {
        public string ResultId { get; set; } = $"PAR-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}".Substring(0, 40);
        public string KoreId { get; set; } = string.Empty;
        public ProofOfCredit? CreditProof { get; set; }
        public ProofOfLiquidityUse? LiquidityProof { get; set; }
        public ProofCorrelation? Correlation { get; set; }
        public SettlementStatus SettlementStatus { get; set; }
        public bool SettlementProven { get; set; }
        /// <summary>
        /// Settlement-truth decision record authorising (or refusing) the proven claim.
        /// Populated whenever <see cref="SettlementProven"/> is asserted; absent means
        /// the claim was never authorised and must be treated as fail-closed downstream.
        /// </summary>
        public PaymentTruthDecisionRecord? CompletionDecision { get; set; }
        public DateTime EvaluatedAt { get; set; } = DateTime.UtcNow;
        public List<string> ValidationMessages { get; set; } = new();
        public string LickSignature { get; set; } = string.Empty;
    }

    #endregion

    #region Sentinel Enforcement (Section 4)

    public class SentinelEnforcementAction
    {
        public string ActionId { get; set; } = $"SEA-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}".Substring(0, 40);
        public string KoreId { get; set; } = string.Empty;
        public string BankCode { get; set; } = string.Empty;
        public SettlementStatus PreviousStatus { get; set; }
        public SettlementStatus NewStatus { get; set; }
        public LedgerState PreviousLedgerState { get; set; }
        public LedgerState ForcedLedgerState { get; set; }
        public bool LedgerStateForced { get; set; }
        public string EnforcementReason { get; set; } = string.Empty;
        public DateTime ExecutedAt { get; set; } = DateTime.UtcNow;
        public string ExecutedBy { get; set; } = "SENTINEL_ENFORCEMENT_ENGINE";
        public string LickSignature { get; set; } = string.Empty;
    }

    public class LedgerStateTransition
    {
        public string TransitionId { get; set; } = $"LST-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}".Substring(0, 40);
        public string KoreId { get; set; } = string.Empty;
        public LedgerState FromState { get; set; }
        public LedgerState ToState { get; set; }
        public string TransitionReason { get; set; } = string.Empty;
        public bool IsForced { get; set; }
        public DateTime TransitionedAt { get; set; } = DateTime.UtcNow;
        public string AuthorizedBy { get; set; } = string.Empty;
        public string LickSignature { get; set; } = string.Empty;
    }

    #endregion

    #region Logic Apps Orchestration (Section 5)

    public class SettlementTruthOrchestratorEvent
    {
        public string EventId { get; set; } = $"STO-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}".Substring(0, 40);
        public string EventType { get; set; } = string.Empty; // OPEN_BANKING_DELTA, BANK_RAIL_CONFIRMATION, SETTLEMENT_EVENT
        public string KoreId { get; set; } = string.Empty;
        public string BankCode { get; set; } = string.Empty;
        public ProofOfCredit? CreditProof { get; set; }
        public ProofOfLiquidityUse? LiquidityProof { get; set; }
        public SettlementStatus ComputedStatus { get; set; }
        public LedgerState BankLedgerState { get; set; }
        public LedgerState TruthLedgerState { get; set; }
        public bool MismatchDetected { get; set; }
        public DateTime SlaDeadline { get; set; }
        public DateTime EventTimestamp { get; set; } = DateTime.UtcNow;
        public string LickSignature { get; set; } = string.Empty;
    }

    public class ForcedAccelerationFlowEvent
    {
        public string EventId { get; set; } = $"FAF-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}".Substring(0, 40);
        public string KoreId { get; set; } = string.Empty;
        public string BankCode { get; set; } = string.Empty;
        public LedgerState EnforcedState { get; set; }
        public bool SlaBreached { get; set; }
        public int SlaBreachMinutes { get; set; }
        public bool LedgerImpairmentFlagged { get; set; }
        public EscalationTier EscalationTier { get; set; }
        public DateTime ExecutedAt { get; set; } = DateTime.UtcNow;
        public string LickSignature { get; set; } = string.Empty;
    }

    public class RegulatorRoutingEvent
    {
        public string EventId { get; set; } = $"RRE-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}".Substring(0, 40);
        public string KoreId { get; set; } = string.Empty;
        public string BankCode { get; set; } = string.Empty;
        public bool LedgerImpairment { get; set; }
        public RegulatorType PrimaryRegulator { get; set; }
        public RegulatorType? SecondaryRegulator { get; set; }
        public RegulatorIncidentPayload? IncidentPayload { get; set; }
        public DateTime RoutedAt { get; set; } = DateTime.UtcNow;
        public string LickSignature { get; set; } = string.Empty;
    }

    public class RegulatorIncidentPayload
    {
        public string IncidentId { get; set; } = $"INC-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}".Substring(0, 40);
        public string SignedTimeline { get; set; } = string.Empty;
        public string UETR { get; set; } = string.Empty;
        public string IMAD { get; set; } = string.Empty;
        public string OMAD { get; set; } = string.Empty;
        public string OpenBankingPayloadHash { get; set; } = string.Empty;
        public int SlaBreachMinutes { get; set; }
        public int SlaThresholdMinutes { get; set; }
        public string SlaBreachMath { get; set; } = string.Empty;
        public DateTime GeneratedAt { get; set; } = DateTime.UtcNow;
        public string LickSignature { get; set; } = string.Empty;
    }

    #endregion

    #region Automated Legal Notice (Section 6)

    public class LegalNotice
    {
        public string NoticeId { get; set; } = $"LN-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}".Substring(0, 40);
        public LegalNoticeType NoticeType { get; set; }
        public string KoreId { get; set; } = string.Empty;
        public string BankCode { get; set; } = string.Empty;
        public string Jurisdiction { get; set; } = string.Empty;
        public string NoticeContent { get; set; } = string.Empty;
        public List<string> Recipients { get; set; } = new(); // bank_treasury, bank_compliance, regulator, internal_legal
        public bool IsFactOnly { get; set; } = true; // No allegations
        public DateTime IssuedAt { get; set; } = DateTime.UtcNow;
        public string SignedBy { get; set; } = "SENTINEL_LEGAL_ENGINE";
        public string LickSignature { get; set; } = string.Empty;
        public bool Delivered { get; set; }
        public DateTime? DeliveredAt { get; set; }
        public string DeliveryMethod { get; set; } = string.Empty;
    }

    public class LegalNoticeTriggerConditions
    {
        public SettlementStatus RequiredSettlementStatus { get; set; } = SettlementStatus.SETTLEMENT_PROVEN;
        public bool SlaBreachRequired { get; set; } = true;
        public bool NoLegalHoldRequired { get; set; } = true;
        public bool NoRegulatoryHoldRequired { get; set; } = true;
    }

    #endregion

    #region Bank-Facing Communication (Section 7)

    public class BankCommunication
    {
        public string CommunicationId { get; set; } = $"BC-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}".Substring(0, 40);
        public string KoreId { get; set; } = string.Empty;
        public string BankCode { get; set; } = string.Empty;
        public BankCommunicationType CommunicationType { get; set; }
        public string Subject { get; set; } = string.Empty;
        public string Content { get; set; } = string.Empty;
        public string Tone { get; set; } = "professional"; // professional, formal, escalated
        public DateTime SentAt { get; set; } = DateTime.UtcNow;
        public string SentTo { get; set; } = string.Empty;
        public bool RequiresResponse { get; set; }
        public DateTime? ResponseDeadline { get; set; }
        public string LickSignature { get; set; } = string.Empty;
    }

    public enum BankCommunicationType
    {
        PRIMARY_SETTLEMENT_CONFIRMATION,
        CHALLENGE_RESPONSE,
        FINAL_CLASSIFICATION_REQUEST
    }

    #endregion

    #region Executive Dashboard (Section 8)

    public class SettlementTruthDashboardData
    {
        public string DashboardId { get; set; } = $"DASH-{DateTime.UtcNow:yyyyMMddHHmmss}";
        public DateTime GeneratedAt { get; set; } = DateTime.UtcNow;
        public List<TransactionSettlementState> TransactionStates { get; set; } = new();
        public int BankVsTruthMismatchCount { get; set; }
        public Dictionary<string, int> TimeInStateHeatmap { get; set; } = new();
        public List<SlaBreachCountdown> SlaBreachCountdowns { get; set; } = new();
        public int RegulatorEscalationsIssued { get; set; }
        public int LegalNoticesSent { get; set; }
        public int TreasuryBypassActivations { get; set; }
        public DashboardView CurrentView { get; set; } = DashboardView.BOARD;
        public string LickSignature { get; set; } = string.Empty;
    }

    public class TransactionSettlementState
    {
        public string KoreId { get; set; } = string.Empty;
        public string BankCode { get; set; } = string.Empty;
        public SettlementStatus SettlementStatus { get; set; }
        public LedgerState BankLedgerState { get; set; }
        public LedgerState TruthLedgerState { get; set; }
        public bool Mismatch { get; set; }
        public TimeSpan TimeInCurrentState { get; set; }
        public DateTime LastUpdated { get; set; }
    }

    public class SlaBreachCountdown
    {
        public string KoreId { get; set; } = string.Empty;
        public string BankCode { get; set; } = string.Empty;
        public int SlaThresholdMinutes { get; set; }
        public int ElapsedMinutes { get; set; }
        public int RemainingMinutes { get; set; }
        public bool Breached { get; set; }
        public DateTime DeadlineUtc { get; set; }
    }

    public enum DashboardView
    {
        BOARD,              // High-level risk & exposure
        TREASURY,           // Liquidity & availability
        LEGAL_COMPLIANCE    // Incidents & notices
    }

    #endregion

    #region Treasury Bypass (Section 9)

    public class TreasuryBypassRequest
    {
        public string RequestId { get; set; } = $"TBR-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}".Substring(0, 40);
        public string KoreId { get; set; } = string.Empty;
        public string BankCode { get; set; } = string.Empty;
        public string SourceVaultId { get; set; } = string.Empty;
        public string DestinationVaultId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string Reason { get; set; } = "Retail posting blocks persist";
        public TreasuryBypassMode Mode { get; set; } = TreasuryBypassMode.STANDBY;
        public DateTime RequestedAt { get; set; } = DateTime.UtcNow;
        public string RequestedBy { get; set; } = string.Empty;
        public string LickSignature { get; set; } = string.Empty;
    }

    public class TreasuryBypassResult
    {
        public string ResultId { get; set; } = $"TBRES-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}".Substring(0, 40);
        public string RequestId { get; set; } = string.Empty;
        public bool Success { get; set; }
        public TreasuryBypassMode ExecutedMode { get; set; }
        public string BridgeTransactionId { get; set; } = string.Empty;
        public decimal AmountCredited { get; set; }
        public string CreditedToVaultId { get; set; } = string.Empty;
        public bool FormalPostingPending { get; set; } = true; // Formal posting trails
        public DateTime ExecutedAt { get; set; } = DateTime.UtcNow;
        public string ExecutedBy { get; set; } = string.Empty;
        public string LickSignature { get; set; } = string.Empty;
        public List<string> Errors { get; set; } = new();
    }

    #endregion

    #region Credit Line Governance (Section 10)

    public class CreditLineGovernanceRule
    {
        /// <summary>Identity the rule is scoped to; without it a rule cannot be applied.</summary>
        public string KoreId { get; set; } = string.Empty;
        public string RuleId { get; set; } = $"CLG-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}".Substring(0, 40);
        public SettlementStatus RequiredSettlementStatus { get; set; } = SettlementStatus.SETTLEMENT_PROVEN;
        public int AccelerationWindowHours { get; set; } = 48;
        public CreditLineGovernanceAction Action { get; set; }
        public bool BlockLongTermCredit { get; set; } = true;
        public bool AllowBridgeCreditOnly { get; set; } = true;
        public string BridgeCreditTenor { get; set; } = "SHORT"; // SHORT, MEDIUM
        public bool BridgeCreditFullySecured { get; set; } = true;
        public bool AutoCancelOnPosting { get; set; } = true;
        public string DebtKillStrategy { get; set; } = "PRESERVE_LEVERAGE";
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
        public string LickSignature { get; set; } = string.Empty;
    }

    public class CreditLineEvaluationResult
    {
        public string EvaluationId { get; set; } = $"CLE-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}".Substring(0, 40);
        public string KoreId { get; set; } = string.Empty;
        public SettlementStatus SettlementStatus { get; set; }
        public int HoursSinceSettlement { get; set; }
        public bool WithinAccelerationWindow { get; set; }
        public CreditLineGovernanceAction RecommendedAction { get; set; }
        public bool LongTermCreditBlocked { get; set; }
        public bool BridgeCreditAllowed { get; set; }
        public string Rationale { get; set; } = string.Empty;
        public DateTime EvaluatedAt { get; set; } = DateTime.UtcNow;
        public string LickSignature { get; set; } = string.Empty;
    }

    #endregion

    #region Global Settlement Truth State

    public class GlobalSettlementTruthState
    {
        public string StateId { get; set; } = $"GSTS-{DateTime.UtcNow:yyyyMMddHHmmss}";
        public bool SentinelArmed { get; set; }
        public bool LogicAppsLive { get; set; }
        public bool RegulatorsRouted { get; set; }
        public bool LegalAutomated { get; set; }
        public bool DashboardRealTime { get; set; }
        public bool WaitingOptional { get; set; } = true; // Calendar-based waiting is optional
        public DateTime ActivatedAt { get; set; } = DateTime.UtcNow;
        public string ActivatedBy { get; set; } = string.Empty;
        public string LickSignature { get; set; } = string.Empty;
    }

    #endregion
}
