using System;
using System.Collections.Generic;

namespace Common.Fabric.SettlementTruth.PostingTruthTrident
{
    #region Enums

    /// <summary>
    /// Core banking systems used by banks globally.
    /// </summary>
    public enum CoreBankingSystem
    {
        Unknown,
        Hogan,      // FIS Hogan (FNB, JPMorgan, BofA, Wells Fargo, NatWest)
        T24,        // Temenos T24 (Nedbank, Investec, Deutsche Bank, ING, HSBC)
        SAP,        // SAP Banking (ABSA, Commerzbank, Lloyds)
        Flexcube,   // Oracle FLEXCUBE (ABN AMRO, Citibank, Emirates NBD)
        Finacle,    // Infosys Finacle (Standard Bank, Capitec, Barclays, BOC, ICBC)
        Mambu,      // Mambu Cloud Banking
        Thought,    // Thought Machine Vault
        FIS,        // FIS Modern Banking Platform
        Temenos,    // Temenos Transact
        Finastra,   // Finastra Fusion
        TCS,        // TCS BaNCS
        Silverlake, // Silverlake Axis
        Custom      // Custom/Proprietary System
    }

    /// <summary>
    /// Severity levels for posting truth violations.
    /// </summary>
    public enum SeverityLevel
    {
        NORMAL,
        SEV_3,      // Minor - Informational
        SEV_2,      // Moderate - Requires attention
        SEV_1,      // Critical - SPENDABLE != POSTED breach
        SEV_0       // Emergency - Systemic failure
    }

    /// <summary>
    /// Types of posting breaches.
    /// </summary>
    public enum PostingBreachType
    {
        NONE,
        SPENDABLE_WITHOUT_POSTING,      // Bank shows SPENDABLE but not POSTED - SEV-1
        AVAILABLE_WITHOUT_POSTING,      // Bank shows AVAILABLE but not POSTED
        POSTING_WITHOUT_SPENDABLE,      // POSTED but bank not showing SPENDABLE
        VISIBILITY_MISMATCH,            // Truth vs Bank state mismatch
        SLA_BREACH,                     // SLA exceeded without posting
        NARRATIVE_SUPPRESSION_VIOLATION // Bank using suppressed narratives
    }

    #endregion

    #region Request/Response Models

    /// <summary>
    /// Request to execute the Posting Truth Trident.
    /// </summary>
    public class PostingTruthTridentRequest
    {
        public string KoreId { get; set; } = string.Empty;
        public string BankSwift { get; set; } = string.Empty;
        public string? Uetr { get; set; }
        public string? CorrelationId { get; set; }
        public decimal? Amount { get; set; }
        public string? Currency { get; set; }
        public string? RequestedBy { get; set; }
        public bool ForceExecution { get; set; } = false;
    }

    /// <summary>
    /// Result of Posting Truth Trident execution.
    /// </summary>
    public class PostingTruthTridentResult
    {
        public string TridentId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string BankSwift { get; set; } = string.Empty;
        public CoreBankingSystem BankCoreSystem { get; set; }
        public string Jurisdiction { get; set; } = string.Empty;
        public DateTime ExecutedAt { get; set; }
        public bool Success { get; set; }
        
        // Breach detection
        public bool BreachDetected { get; set; }
        public SeverityLevel SeverityLevel { get; set; }
        
        // Three atomic components
        public TreasuryPostingInstruction? TreasuryPostingInstruction { get; set; }
        public RegulatorEscalationPack? RegulatorEscalationPack { get; set; }
        public SentinelEnforcementRuleResult? SentinelEnforcementResult { get; set; }
        
        // Evidence
        public EvidenceAnchor? EvidenceAnchor { get; set; }
        public string? LickSignature { get; set; }
        
        // Error handling
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
    }

    /// <summary>
    /// Result of SPENDABLE != POSTED breach detection.
    /// </summary>
    public class SpendablePostingBreachResult
    {
        public string KoreId { get; set; } = string.Empty;
        public string BankSwift { get; set; } = string.Empty;
        public DateTime DetectedAt { get; set; }
        public bool BreachDetected { get; set; }
        public string? BreachId { get; set; }
        public PostingBreachType BreachType { get; set; }
        public string? BreachDescription { get; set; }
        public LedgerState TruthLedgerState { get; set; }
        public LedgerState BankReportedState { get; set; }
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
    }

    #endregion

    #region Treasury Posting Instruction

    /// <summary>
    /// Treasury Posting Instruction - Component 1 of the Trident (MANDATORY).
    /// Forces posting logic - not requested, compelled.
    /// </summary>
    public class TreasuryPostingInstruction
    {
        public string InstructionId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string BankSwift { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
        public CoreBankingSystem CoreSystem { get; set; }
        public string Jurisdiction { get; set; } = string.Empty;
        public DateTime GeneratedAt { get; set; }
        public bool IsMandatory { get; set; } = true;
        
        // Instruction content
        public string PostingInstructionText { get; set; } = string.Empty;
        public string DeskNormalization { get; set; } = string.Empty;
        public string LanguageAdapter { get; set; } = string.Empty;
        
        // SLA
        public int SlaHours { get; set; }
        public DateTime SlaDeadline { get; set; }
        
        // Signature
        public string? LickSignature { get; set; }
        
        // Status
        public bool Success { get; set; }
        public string? ErrorMessage { get; set; }
    }

    #endregion

    #region Regulator Escalation Pack

    /// <summary>
    /// Regulator Escalation Pack - Component 2 of the Trident (CONDITIONAL).
    /// Generated when breach is detected.
    /// </summary>
    public class RegulatorEscalationPack
    {
        public string PackId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string Jurisdiction { get; set; } = string.Empty;
        public DateTime GeneratedAt { get; set; }
        
        // Regulator details
        public string PrimaryRegulator { get; set; } = string.Empty;
        public string PrimaryRegulatorName { get; set; } = string.Empty;
        public string SecondaryRegulator { get; set; } = string.Empty;
        public string SecondaryRegulatorName { get; set; } = string.Empty;
        public string EscalationEmail { get; set; } = string.Empty;
        public string ComplianceFramework { get; set; } = string.Empty;
        public bool RequiresHumanGate { get; set; }
        
        // Escalation content
        public string EscalationSubject { get; set; } = string.Empty;
        public string EscalationBody { get; set; } = string.Empty;
        
        // Breach details
        public string? BreachId { get; set; }
        public PostingBreachType BreachType { get; set; }
        public LedgerState TruthState { get; set; }
        public LedgerState BankState { get; set; }
        
        // Evidence
        public string EvidenceHash { get; set; } = string.Empty;
        public string? LickSignature { get; set; }
        
        // Status
        public bool Success { get; set; }
        public string? ErrorMessage { get; set; }
    }

    #endregion

    #region Sentinel Enforcement Rule

    /// <summary>
    /// Sentinel Enforcement Rule Result - Component 3 of the Trident (NON-OPTIONAL).
    /// Auto-enforcement via Sentinel - policy-as-law, not monitoring.
    /// </summary>
    public class SentinelEnforcementRuleResult
    {
        public string RuleId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string BankSwift { get; set; } = string.Empty;
        public string Jurisdiction { get; set; } = string.Empty;
        public DateTime ExecutedAt { get; set; }
        public bool IsNonOptional { get; set; } = true;
        
        // Actions executed
        public List<string> ActionsExecuted { get; set; } = new();
        public bool InternalManipulationPathsFrozen { get; set; }
        public bool ImmutableAuditBundleEmitted { get; set; }
        public bool BankAwareTelemetryEnabled { get; set; }
        public bool LedgerStateForced { get; set; }
        public LedgerState? ForcedToState { get; set; }
        
        // Audit
        public string AuditBundleHash { get; set; } = string.Empty;
        public string? LickSignature { get; set; }
        
        // Status
        public bool Success { get; set; }
        public string? ErrorMessage { get; set; }
    }

    #endregion

    #region Bank Core System Mapping

    /// <summary>
    /// Mapping of bank SWIFT code to core banking system.
    /// </summary>
    public class BankCoreSystemMapping
    {
        public string BankSwift { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
        public CoreBankingSystem CoreSystem { get; set; }
        public string Country { get; set; } = string.Empty;
        public string Jurisdiction { get; set; } = string.Empty;
        
        // Additional metadata
        public string? ParentBank { get; set; }
        public string? Region { get; set; }
        public bool IsCorrespondentBank { get; set; }
        public bool SupportsRealTimePosting { get; set; }
        public int DefaultSlaHours { get; set; } = 24;
    }

    #endregion

    #region Regulator Routing

    /// <summary>
    /// Regulator routing configuration for jurisdiction.
    /// </summary>
    public class RegulatorRouting
    {
        public string Jurisdiction { get; set; } = string.Empty;
        public string PrimaryRegulator { get; set; } = string.Empty;
        public string PrimaryRegulatorName { get; set; } = string.Empty;
        public string SecondaryRegulator { get; set; } = string.Empty;
        public string SecondaryRegulatorName { get; set; } = string.Empty;
        public string EscalationEmail { get; set; } = string.Empty;
        public string ComplianceFramework { get; set; } = string.Empty;
        public int SlaHours { get; set; }
        public bool RequiresHumanGate { get; set; }
        
        // Additional routing
        public string? TertiaryRegulator { get; set; }
        public string? EmergencyContact { get; set; }
        public List<string> SupportedLanguages { get; set; } = new() { "en" };
    }

    #endregion

    #region Evidence Anchor

    /// <summary>
    /// Evidence anchor for immutable audit trail.
    /// Anchored to: report + hash + chain
    /// </summary>
    public class EvidenceAnchor
    {
        public string AnchorId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public DateTime GeneratedAt { get; set; }
        
        // Hash anchoring
        public string EvidenceHash { get; set; } = string.Empty;
        public string ChainAnchorHash { get; set; } = string.Empty;
        
        // Report reference
        public string? ReportId { get; set; }
        public string? ReportType { get; set; }
        
        // UETR cutoff locks
        public string? UetrCutoffLock { get; set; }
        
        // SWIFT message references
        public string? Mt103Reference { get; set; }
        public string? Mt900Reference { get; set; }
        public string? Mt910Reference { get; set; }
        public string? Mt950Reference { get; set; }
        public string? GpiReference { get; set; }
        
        // Human gate confirmation
        public bool HumanTierAGateConfirmed { get; set; }
        public string? ConfirmedBy { get; set; }
        public DateTime? ConfirmedAt { get; set; }
    }

    #endregion

    #region Posting Truth Records

    /// <summary>
    /// Record of posting truth enforcement.
    /// </summary>
    public class PostingTruthRecord
    {
        public string TridentId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string BankSwift { get; set; } = string.Empty;
        public string Jurisdiction { get; set; } = string.Empty;
        public bool BreachDetected { get; set; }
        public SeverityLevel SeverityLevel { get; set; }
        public DateTime ExecutedAt { get; set; }
        public EvidenceAnchor? EvidenceAnchor { get; set; }
        public bool Resolved { get; set; }
        public DateTime? ResolvedAt { get; set; }
        public string? ResolutionNotes { get; set; }
    }

    /// <summary>
    /// Record of SPENDABLE != POSTED breach.
    /// </summary>
    public class SpendablePostingBreachRecord
    {
        public string BreachId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string BankSwift { get; set; } = string.Empty;
        public PostingBreachType BreachType { get; set; }
        public LedgerState TruthState { get; set; }
        public LedgerState BankState { get; set; }
        public DateTime DetectedAt { get; set; }
        public bool Resolved { get; set; }
        public DateTime? ResolvedAt { get; set; }
        public string? ResolutionNotes { get; set; }
    }

    #endregion

    #region Monitor Results

    /// <summary>
    /// Result of posting truth monitoring cycle.
    /// </summary>
    public class PostingTruthMonitorResult
    {
        public DateTime MonitoredAt { get; set; }
        public bool Success { get; set; }
        public int TotalMonitored { get; set; }
        public int BreachesDetected { get; set; }
        public List<PostingTruthTridentResult> TridentResults { get; set; } = new();
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
    }

    #endregion
}
