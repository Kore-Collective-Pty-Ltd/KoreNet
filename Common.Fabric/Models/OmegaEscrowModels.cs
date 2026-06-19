using System;
using System.Collections.Generic;

namespace Common.Fabric.Models
{
    /// <summary>
    /// Omega KESF OneKore Quest KoreNation Escrow Smart Contract Models
    /// Production-ready, military-grade, omniversal escrow orchestration
    /// </summary>
    
    public class OmegaEscrowRequest
    {
        public string? RequestId { get; set; }
        public string SourceVaultId { get; set; } = string.Empty;
        public string DestinationAccount { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string Purpose { get; set; } = string.Empty;
        
        // Bank/SWIFT Details
        public string BeneficiaryName { get; set; } = string.Empty;
        public string BeneficiaryAccountNumber { get; set; } = string.Empty;
        public string BeneficiaryBankName { get; set; } = string.Empty;
        public string BeneficiarySwiftBic { get; set; } = string.Empty;
        public string BeneficiaryCountry { get; set; } = string.Empty;
        
        // Authorization
        public List<string> AuthorizedSigners { get; set; } = new();
        public int RequiredSignatures { get; set; } = 2;
        
        // Compliance Metadata
        public string SourceOfFunds { get; set; } = string.Empty;
        public string ComplianceReference { get; set; } = string.Empty;
        public bool RequiresBoardApproval { get; set; }
        public bool RequiresTreasurySignOff { get; set; } = true;
        public bool RequiresLegalSignOff { get; set; } = true;
        
        // KoreNation/Quest Integration
        public bool EnableKoreNationGovernance { get; set; } = true;
        public bool EnableQuestTwoPhaseCommit { get; set; } = true;
        public bool EnableOneKoreIntegration { get; set; } = true;
        
        // Omniversal Features
        public bool EnableOmniversalOrchestration { get; set; } = true;
        public bool EnableMilitaryGradeSecurity { get; set; } = true;
        public bool EnableWorldExpertValidation { get; set; } = true;
        
        // Settlement Configuration
        public string SettlementType { get; set; } = "T+0";
        public int BankConfirmationTimeoutMinutes { get; set; } = 120;
        public int DisputeWindowHours { get; set; } = 24;
        
        // Additional Metadata
        public Dictionary<string, object> Metadata { get; set; } = new();
    }

    public class OmegaEscrowResult
    {
        public bool Success { get; set; }
        public string EscrowId { get; set; } = string.Empty;
        public string EscrowContractHash { get; set; } = string.Empty;
        public string TreasuryHoldId { get; set; } = string.Empty;
        public string Uetr { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string SettlementId { get; set; } = string.Empty;
        public string UllBroadcastId { get; set; } = string.Empty;
        public string TransactionHash { get; set; } = string.Empty;
        public string ComplianceProof { get; set; } = string.Empty;
        public string BankInstructionReference { get; set; } = string.Empty;
        public string ClientPortalRef { get; set; } = string.Empty;
        public string ReleaseCode { get; set; } = string.Empty;
        
        // Step Status
        public OmegaEscrowStepStatus StepStatus { get; set; } = new();
        
        // KoreNation/Quest Results
        public string KoreNationGovernanceId { get; set; } = string.Empty;
        public string QuestTransactionId { get; set; } = string.Empty;
        public string OneKoreIntegrationId { get; set; } = string.Empty;
        
        // Timestamps
        public DateTime CreatedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
        public DateTime? BankConfirmationReceivedAt { get; set; }
        public DateTime? FundsVisibleAt { get; set; }
        
        // Rollback Information
        public bool RollbackExecuted { get; set; }
        public string? RollbackReason { get; set; }
        public string? IncidentRecordId { get; set; }
        
        // KIP Pack Reference
        public string? KipPackReference { get; set; }
        public List<string> GeneratedDocuments { get; set; } = new();
        
        // Error Information
        public string ErrorMessage { get; set; } = string.Empty;
        public List<string> ValidationErrors { get; set; } = new();
    }

    public class OmegaEscrowStepStatus
    {
        public StepState Step1_PreExecutionValidation { get; set; } = StepState.Pending;
        public StepState Step2_EscrowContractGeneration { get; set; } = StepState.Pending;
        public StepState Step3_TreasuryFundReservation { get; set; } = StepState.Pending;
        public StepState Step4_BankPaymentInstructionComposition { get; set; } = StepState.Pending;
        public StepState Step5_DualSignOffAndSwiftDispatch { get; set; } = StepState.Pending;
        public StepState Step6_UetrAttachmentAndAuditUpdate { get; set; } = StepState.Pending;
        public StepState Step7_BankCreditConfirmationMonitoring { get; set; } = StepState.Pending;
        public StepState Step8_MultisigReleaseAndPortalVisibility { get; set; } = StepState.Pending;
        
        public string CurrentStep { get; set; } = "Step1_PreExecutionValidation";
        public DateTime LastUpdated { get; set; } = DateTime.UtcNow;
        public Dictionary<string, StepDetails> StepDetails { get; set; } = new();
    }

    public enum StepState
    {
        Pending,
        InProgress,
        Completed,
        Failed,
        Skipped,
        RolledBack
    }

    public class StepDetails
    {
        public StepState State { get; set; }
        public DateTime? StartedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
        public string? TransactionHash { get; set; }
        public string? AuditLogId { get; set; }
        public string? ErrorMessage { get; set; }
        public Dictionary<string, object> Metadata { get; set; } = new();
    }

    public class OmegaEscrowContract
    {
        public string EscrowId { get; set; } = string.Empty;
        public string Platform { get; set; } = "KoreNet Omega Escrow Framework";
        public string ContractType { get; set; } = "Multisig Escrow with On-Chain Anchor + Off-Chain Bank Settlement";
        public string CurrencyHandling { get; set; } = "Fiat-Rail with On-Chain Stablecoin Mirror";
        public string SettlementPolicy { get; set; } = "T+0 Subject to Bank Confirmation";
        
        // Signers
        public List<string> RequiredSigners { get; set; } = new() { "Treasury", "Legal" };
        public int SignatureThreshold { get; set; } = 2;
        
        // Release Conditions
        public List<string> ReleaseConditions { get; set; } = new()
        {
            "BANK_CREDIT_CONFIRMATION_RECEIVED",
            "TREASURY_RELEASE_APPROVED",
            "CLIENT_PORTAL_VISIBILITY_FLAG_SET"
        };
        
        // Dispute and Audit
        public int DisputeWindowHours { get; set; } = 24;
        public bool AuditTrailEnabled { get; set; } = true;
        public bool LickSignatureRequired { get; set; } = true;
        public bool ImmutableAuditRecord { get; set; } = true;
        
        // On-Chain Anchor
        public string? OnChainAnchorHash { get; set; }
        public string? OnChainNetwork { get; set; }
        public DateTime? AnchoredAt { get; set; }
        
        // Contract State
        public OmegaEscrowContractState State { get; set; } = OmegaEscrowContractState.Created;
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
        public DateTime? FundedAt { get; set; }
        public DateTime? ReleasedAt { get; set; }
        public DateTime? CancelledAt { get; set; }
    }

    public enum OmegaEscrowContractState
    {
        Created,
        Funded,
        PendingBankConfirmation,
        ReadyForRelease,
        Released,
        Cancelled,
        Disputed,
        RolledBack
    }

    public class QuestOrchestrationContext
    {
        public string QuestTransactionId { get; set; } = string.Empty;
        public string Phase { get; set; } = "PREPARE";
        public bool TwoPhaseCommitEnabled { get; set; } = true;
        public DateTime PrepareStartedAt { get; set; }
        public DateTime? CommitStartedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
        public string Status { get; set; } = "PENDING";
        public string? AbortReason { get; set; }
        public Dictionary<string, object> QuantumLedgerProof { get; set; } = new();
    }

    public class OneKoreIntegrationContext
    {
        public string IntegrationId { get; set; } = string.Empty;
        public bool CrossModuleValidationEnabled { get; set; } = true;
        public bool OmniversalOrchestrationEnabled { get; set; } = true;
        public List<string> IntegratedModules { get; set; } = new()
        {
            "KoreID",
            "KorePulse",
            "KoreGuard",
            "KoreRouter",
            "KoreSettlement",
            "KoreNation",
            "MasterVault",
            "LICK",
            "ULL"
        };
        public Dictionary<string, bool> ModuleHealthStatus { get; set; } = new();
        public DateTime LastHealthCheckAt { get; set; }
    }

    public class MilitaryGradeSecurityContext
    {
        public string SecurityLevel { get; set; } = "OMEGA_MILITARY_GRADE";
        public bool QuantumResistantEncryption { get; set; } = true;
        public bool PostQuantumCryptography { get; set; } = true;
        public bool HsmIntegration { get; set; } = true;
        public bool ZeroTrustArchitecture { get; set; } = true;
        public bool MtlsEnabled { get; set; } = true;
        public bool LickHmacAuthentication { get; set; } = true;
        public string EncryptionAlgorithm { get; set; } = "AES-256-GCM";
        public string SignatureAlgorithm { get; set; } = "HMAC-SHA256";
        public string HashAlgorithm { get; set; } = "SHA3-512";
        public List<string> SecurityLayers { get; set; } = new()
        {
            "Transport Layer Security (TLS 1.3)",
            "Mutual TLS Authentication",
            "LICK HMAC Signature Verification",
            "Multi-Signature Authorization",
            "Quantum-Resistant Key Exchange",
            "Hardware Security Module Integration",
            "Zero-Trust Network Architecture"
        };
    }

    public class WorldExpertValidationContext
    {
        public string ValidationId { get; set; } = string.Empty;
        public bool QuantumCapabilitiesValidated { get; set; }
        public bool AiIntelligenceValidated { get; set; }
        public bool BlockchainMasteryValidated { get; set; }
        public bool FinancialEngineeringValidated { get; set; }
        public bool GlobalComplianceValidated { get; set; }
        public bool AdvancedSecurityValidated { get; set; }
        public bool PredictiveAnalyticsValidated { get; set; }
        public bool CrossChainIntegrationValidated { get; set; }
        public double OverallValidationScore { get; set; }
        public string ExpertiseLevel { get; set; } = "World Expert";
        public DateTime ValidatedAt { get; set; }
    }

    public class OmegaEscrowNotification
    {
        public string NotificationId { get; set; } = string.Empty;
        public string EscrowId { get; set; } = string.Empty;
        public OmegaNotificationStage Stage { get; set; }
        public List<string> Recipients { get; set; } = new();
        public string Subject { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
        public Dictionary<string, object> Data { get; set; } = new();
        public DateTime SentAt { get; set; }
        public bool Delivered { get; set; }
    }

    public enum OmegaNotificationStage
    {
        Initiation,
        SwiftDispatch,
        BankPosting,
        Release,
        Rollback,
        Dispute
    }

    public class OmegaEscrowRollbackPolicy
    {
        public bool AutoRollbackOnBankReject { get; set; } = true;
        public bool AutoRollbackOnTimeout { get; set; } = true;
        public int TimeoutHours { get; set; } = 24;
        public List<string> NotifyOnRollback { get; set; } = new() { "Compliance", "Executive", "Treasury", "Legal" };
        public bool CreateIncidentRecord { get; set; } = true;
        public bool UnreserveFundsOnRollback { get; set; } = true;
        public bool PreserveAuditTrail { get; set; } = true;
    }

    public class BankPaymentInstruction
    {
        public string InstructionId { get; set; } = string.Empty;
        public string Uetr { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string PaymentType { get; set; } = "RTGS";
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public DateTime ValueDate { get; set; }
        
        // Beneficiary Details
        public string BeneficiaryName { get; set; } = string.Empty;
        public string BeneficiaryAccountNumber { get; set; } = string.Empty;
        public string BeneficiaryBankName { get; set; } = string.Empty;
        public string BeneficiarySwiftBic { get; set; } = string.Empty;
        public string BeneficiaryCountry { get; set; } = string.Empty;
        
        // Originator Details
        public string OriginatorName { get; set; } = string.Empty;
        public string OriginatorAccountNumber { get; set; } = string.Empty;
        public string OriginatorBankName { get; set; } = string.Empty;
        public string OriginatorSwiftBic { get; set; } = string.Empty;
        
        // Message Content
        public string Mt103Message { get; set; } = string.Empty;
        public string Pacs008Message { get; set; } = string.Empty;
        
        // Compliance References
        public string ComplianceCertificateNumber { get; set; } = string.Empty;
        public string PrimaryPidCode { get; set; } = string.Empty;
        public string SecondaryPidCode { get; set; } = string.Empty;
        
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
    }

    public class TreasuryApprovalPayload
    {
        public string ApprovalId { get; set; } = string.Empty;
        public string EscrowId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public List<TreasurySignature> Signatures { get; set; } = new();
        public int RequiredSignatures { get; set; } = 2;
        public bool TreasurySignerApproved { get; set; }
        public bool LegalSignerApproved { get; set; }
        public DateTime? ApprovedAt { get; set; }
        public string Status { get; set; } = "PENDING";
    }

    public class TreasurySignature
    {
        public string SignerId { get; set; } = string.Empty;
        public string SignerRole { get; set; } = string.Empty;
        public string Signature { get; set; } = string.Empty;
        public string Timestamp { get; set; } = string.Empty;
        public string Nonce { get; set; } = string.Empty;
        public DateTime SignedAt { get; set; }
    }

    public class OmegaEscrowAuditEntry
    {
        public string AuditId { get; set; } = string.Empty;
        public string EscrowId { get; set; } = string.Empty;
        public string Operation { get; set; } = string.Empty;
        public string Step { get; set; } = string.Empty;
        public string Actor { get; set; } = string.Empty;
        public string Details { get; set; } = string.Empty;
        public string ImmutableHash { get; set; } = string.Empty;
        public string LickSignature { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; } = DateTime.UtcNow;
        public Dictionary<string, object> Metadata { get; set; } = new();
    }
}
