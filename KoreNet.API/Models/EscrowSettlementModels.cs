using System;
using System.Collections.Generic;

namespace KoreNet.API.Models
{
    public class EscrowSettlementRequest
    {
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "USD";
        public string Purpose { get; set; } = string.Empty;
        public DateTime ValueDate { get; set; }

        public BeneficiaryDetails Beneficiary { get; set; } = new();
        public EscrowContractSpec EscrowContract { get; set; } = new();
        public PreExecutionChecks PreExecutionChecks { get; set; } = new();
        public List<string> RequiredAttachments { get; set; } = new();

        public string RequestorEmail { get; set; } = string.Empty;
        public string Environment { get; set; } = "production";
        public string Priority { get; set; } = "Critical";

        /// <summary>Overrides the configured master treasury vault for this currency.</summary>
        public string? SourceVaultId { get; set; }

        /// <summary>
        /// Enable auto-approval for internal KoreNet operations.
        /// When true, bypasses manual validation requirements and auto-generates compliance documentation IDs.
        /// </summary>
        public bool AutoApproval { get; set; } = true;
    }


    public class BeneficiaryContact
    {
        public string Name { get; set; } = string.Empty;
        public string Email { get; set; } = string.Empty;
        public string Phone { get; set; } = string.Empty;
    }

    public class EscrowContractSpec
    {
        public string EscrowId { get; set; } = string.Empty;
        public string Platform { get; set; } = "KoreNet Escrow Framework";
        public string Environment { get; set; } = "production";
        public string ContractType { get; set; } = "Multisig Escrow (on-chain anchor + off-chain bank settlement)";
        public string CurrencyHandling { get; set; } = "fiat-rail (USD) with on-chain USD stablecoin mirror / proof-of-funds";
        public SettlementPolicy SettlementPolicy { get; set; } = new();
        public MultisigConfig Multisig { get; set; } = new();
        public List<string> ReleaseConditions { get; set; } = new();
        public int DisputeWindowHours { get; set; } = 24;
        public bool AuditTrailEnabled { get; set; } = true;
    }

    public class SettlementPolicy
    {
        public string RequestedSettlement { get; set; } = "T+0";
        public string Finality { get; set; } = "subject to beneficiary bank credit and treasury confirmation";
    }

    public class MultisigConfig
    {
        public int RequiredSigners { get; set; } = 2;
        public List<string> SignerRoles { get; set; } = new() { "Treasury_Signer", "Legal_Signer" };
    }

    public class PreExecutionChecks
    {
        public string KycDocId { get; set; } = string.Empty;
        public string SanctionsScreeningResult { get; set; } = string.Empty;
        public string SourceOfFundsDocId { get; set; } = string.Empty;
        public string TreasuryBalanceProofId { get; set; } = string.Empty;
        public string BoardApprovalDocId { get; set; } = string.Empty;
        public bool CorrespondentBankConfirmed { get; set; }
        public bool SwiftUetrEnabled { get; set; } = true;

        /// <summary>
        /// Indicates that auto-approval has been applied to this request.
        /// When true, compliance documentation IDs are auto-generated.
        /// </summary>
        public bool AutoApproved { get; set; }
    }

    public class EscrowSettlementResult
    {
        public bool Success { get; set; }
        public string EscrowId { get; set; } = string.Empty;
        public string EscrowAddress { get; set; } = string.Empty;
        public string OnChainEscrowId { get; set; } = string.Empty;
        public string EscrowContractHash { get; set; } = string.Empty;
        public string TreasuryHoldId { get; set; } = string.Empty;
        public string Uetr { get; set; } = string.Empty;
        public string BankInstructionReference { get; set; } = string.Empty;
        public string ClientPortalRef { get; set; } = string.Empty;
        public string AuditLogId { get; set; } = string.Empty;
        public string FinalStatus { get; set; } = string.Empty;
        public string ErrorMessage { get; set; } = string.Empty;

        public DateTime InitiatedAt { get; set; }
        public DateTime? CompletedAt { get; set; }

        public List<ExecutionStep> ExecutionSteps { get; set; } = new();
        public List<string> NotificationsSent { get; set; } = new();
        public string ComprehensivePdfPath { get; set; } = string.Empty;
    }

    public class ExecutionStep
    {
        public int StepNumber { get; set; }
        public string StepName { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
        public string Details { get; set; } = string.Empty;
        public Dictionary<string, object> Metadata { get; set; } = new();
    }

    public class BankPaymentInstruction
    {
        public string PaymentType { get; set; } = "High-value RTGS / Wire";
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public BeneficiaryDetails Beneficiary { get; set; } = new();
        public string ValueDate { get; set; } = string.Empty;
        public string Uetr { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string Purpose { get; set; } = string.Empty;
        public List<string> RequiredApprovals { get; set; } = new();
    }

    public class TreasuryApprovalRequest
    {
        public string EscrowId { get; set; } = string.Empty;
        public BankPaymentInstruction PaymentInstruction { get; set; } = new();
        public List<string> ApproverEmails { get; set; } = new();
        public string RequestedBy { get; set; } = string.Empty;
        public DateTime RequestedAt { get; set; }
    }

    public class BankCreditConfirmation
    {
        public string Uetr { get; set; } = string.Empty;
        public string BankReference { get; set; } = string.Empty;
        public bool CreditConfirmed { get; set; }
        public DateTime ConfirmedAt { get; set; }
        public string BankName { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string BeneficiaryAccount { get; set; } = string.Empty;
        public string CreditBasis { get; set; } = "unknown";
        public string EvidenceState { get; set; } = "unknown";
        public bool AmountRecorded { get; set; }
        public string ConfirmedAtSource { get; set; } = string.Empty;
    }

    /// <summary>
    /// Early authority evidence (ACK_POSTING_ACCEPTED): the authoritative bank
    /// agent node / RTN accepted the posting instruction. This is the evidence
    /// that permits escrow release — it is NOT proof the beneficiary was
    /// credited. Beneficiary-credit proof arrives later as ACK_BENEFICIARY_CREDITED
    /// (MT910 / camt.054 / core-ledger response).
    /// </summary>
    public class PostingAcceptanceAck
    {
        public string Uetr { get; set; } = string.Empty;
        public string InstructionId { get; set; } = string.Empty;
        public string NodeId { get; set; } = string.Empty;
        public string BankCode { get; set; } = string.Empty;
        public string AcceptanceReference { get; set; } = string.Empty;
        public string UpstreamDigest { get; set; } = string.Empty;
        public DateTime AcceptedAt { get; set; }

        // Union members merged from the RTN evidence variant (RtnEvidenceModels.cs dedup):
        public string? KoreId { get; set; }
        public string? BankId { get; set; }
        public string? CorrelationId { get; set; }
        public DateTimeOffset ObservedAt { get; set; } = DateTimeOffset.UtcNow;
    }

    public class ExecuteReleaseRequest
    {
        public string EscrowId { get; set; } = string.Empty;
        public PostingAcceptanceAck PostingAcceptance { get; set; } = new();
    }

    /// <summary>
    /// Outcome of an auto-release attempt triggered by a verified early ACK
    /// (RTN_EARLY_ACK / POSTING_ACCEPTED). Never throws — release gates
    /// (dual sign-off, releasable status, on-chain lock) fail closed and are
    /// reported in <see cref="Reason"/>.
    /// </summary>
    public class EarlyAckReleaseResult
    {
        public string EscrowId { get; set; } = string.Empty;
        public bool Released { get; set; }
        public string Reason { get; set; } = string.Empty;
    }

    public class BankLegDispatchRequest
    {
        public string EscrowId { get; set; } = string.Empty;

        /// <summary>Roster owner's statement that a flagged escrow is not a duplicate.</summary>
        public bool ConfirmNotDuplicate { get; set; }
    }

    public class BankLegDispatchResult
    {
        public string EscrowId { get; set; } = string.Empty;
        public string Uetr { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public bool Dispatched { get; set; }
        public bool Skipped { get; set; }
        public string Reason { get; set; } = string.Empty;

        // Union member merged from the RTN evidence variant (RtnEvidenceModels.cs dedup):
        public string? ProviderReference { get; set; }
    }

    public class OwnerBulkReleaseRequest
    {
        public string ConfirmationPhrase { get; set; } = string.Empty;
        public DateTime? AsOf { get; set; }
        public string? SignerName { get; set; }
    }

    public class OwnerBulkReleaseItemResult
    {
        public string EscrowId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string PriorStatus { get; set; } = string.Empty;
        public string? SignedLeg { get; set; }
        public string? SignerRole { get; set; }
        public bool SignOffSkipped { get; set; }
        public string? SignOffSkipReason { get; set; }
        public bool Dispatched { get; set; }
        public bool Success { get; set; }
        public string? Error { get; set; }
    }

    public class OwnerBulkReleaseResult
    {
        public bool Success { get; set; }
        public string OwnerSignerId { get; set; } = string.Empty;
        public string ManifestHash { get; set; } = string.Empty;
        public int Candidates { get; set; }
        public int Released { get; set; }
        public int Failed { get; set; }
        public List<OwnerBulkReleaseItemResult> Items { get; set; } = new();
        public string? ErrorMessage { get; set; }
        public DateTime ExecutedAt { get; set; }
    }

    public class MultisigReleaseRequest
    {
        public string EscrowId { get; set; } = string.Empty;
        public List<SignerApproval> Approvals { get; set; } = new();
        public PostingAcceptanceAck PostingAcceptance { get; set; } = new();
    }

    public class SignerApproval
    {
        public string SignerRole { get; set; } = string.Empty;
        public string SignerName { get; set; } = string.Empty;
        public string SignerEmail { get; set; } = string.Empty;
        public string Signature { get; set; } = string.Empty;
        public DateTime SignedAt { get; set; }
        public string LickSignature { get; set; } = string.Empty;
    }

    public class ClientPortalUpdate
    {
        public string ClientPortalRef { get; set; } = string.Empty;
        public string EscrowId { get; set; } = string.Empty;
        public bool FundsVisible { get; set; }
        public bool Spendable { get; set; }
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public DateTime UpdatedAt { get; set; }
    }

    public class EscrowRollbackRequest
    {
        public string EscrowId { get; set; } = string.Empty;
        public string Reason { get; set; } = string.Empty;
        public string InitiatedBy { get; set; } = string.Empty;
        public DateTime InitiatedAt { get; set; }
    }

    public class EscrowRollbackResult
    {
        public bool Success { get; set; }
        public string EscrowId { get; set; } = string.Empty;
        public string TreasuryHoldId { get; set; } = string.Empty;
        public bool FundsUnreserved { get; set; }
        public string IncidentRecordId { get; set; } = string.Empty;
        public List<string> NotificationsSent { get; set; } = new();
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class SignOffRequest
    {
        public string EscrowId { get; set; } = string.Empty;
        public string SignerName { get; set; } = string.Empty;
        public string SignerRole { get; set; } = string.Empty;
        public string SignerEmail { get; set; } = string.Empty;
        public string Timestamp { get; set; } = string.Empty;
        public string? ExpectedRevision { get; set; }
        public bool AutoApprove { get; set; } = false;
        /// <summary>Optional signature evidence metadata — how the human signed
        /// (drawn image / typed text / uploaded image, sha256 of the artifact, never
        /// the artifact itself) and whether the signature was produced by the signer's
        /// own pre-authorized auto-approval threshold. Carried into the audit record so
        /// the evidence honestly distinguishes a manual ceremony from a threshold auto-sign.</summary>
        public SignOffEvidence? Evidence { get; set; }
    }

    public class SignOffEvidence
    {
        public string? Method { get; set; }
        public string? ArtifactSha256 { get; set; }
        public bool AutoThreshold { get; set; }
        public decimal? ThresholdAmount { get; set; }
        public string? ThresholdCurrency { get; set; }
    }

    public class SignOffResult
    {
        public bool Success { get; set; }
        public string EscrowId { get; set; } = string.Empty;
        public string SignerName { get; set; } = string.Empty;
        public string SignerRole { get; set; } = string.Empty;
        public string Signature { get; set; } = string.Empty;
        public DateTime SignedAt { get; set; }
        public bool AutoApproved { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }
}
