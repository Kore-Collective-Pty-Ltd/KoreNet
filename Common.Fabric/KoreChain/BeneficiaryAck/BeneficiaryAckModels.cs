using System;
using System.Collections.Generic;

namespace Common.Fabric.KoreChain.BeneficiaryAck
{
    /// <summary>
    /// On-chain transaction record for beneficiary acknowledgment tracking.
    /// Maps to KoreChain smart contract struct.
    /// </summary>
    public class KoreTxAckRecord
    {
        public string TxId { get; set; } = string.Empty;
        public string Sender { get; set; } = string.Empty;
        public string Beneficiary { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "ZAR";
        public TxStatus Status { get; set; } = TxStatus.INIT;
        public bool BeneficiaryAck { get; set; }
        public bool AckVisible { get; set; }
        public string AckEvidenceHash { get; set; } = string.Empty;
        public DateTime AckTimestamp { get; set; }
        public AckMethod AckMethod { get; set; } = AckMethod.NONE;
        public string AckSignedBy { get; set; } = string.Empty;
        
        // Additional KoreNet identifiers
        public string KoreId { get; set; } = string.Empty;
        public string Uetr { get; set; } = string.Empty;
        public string Trn { get; set; } = string.Empty;
        
        public DateTime CreatedAt { get; set; }
        public DateTime UpdatedAt { get; set; }
    }

    public enum TxStatus
    {
        INIT = 0,
        SENT = 1,
        SETTLED = 2,
        REJECTED = 3
    }

    public enum AckMethod
    {
        NONE = 0,
        ONCHAIN_SIG = 1,
        OFFCHAIN_WEBHOOK = 2,
        OPERATOR_OVERRIDE = 3
    }

    /// <summary>
    /// Off-chain audit document for ACK evidence and approvals.
    /// Stored in immutable audit storage with hash anchored on-chain.
    /// </summary>
    public class AckAuditDocument
    {
        public string TxId { get; set; } = string.Empty;
        public string Uetr { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public AckDetails Ack { get; set; } = new();
        public DateTime CreatedAt { get; set; }
        public string StorageUri { get; set; } = string.Empty;
    }

    public class AckDetails
    {
        public bool Visible { get; set; }
        public string Method { get; set; } = string.Empty;
        public AckEvidence Evidence { get; set; } = new();
        public DateTime MadeVisibleAt { get; set; }
        public string MadeVisibleBy { get; set; } = string.Empty;
        public AckApproval Approval { get; set; } = new();
    }

    public class AckEvidence
    {
        public string PayloadHash { get; set; } = string.Empty;
        public string Signature { get; set; } = string.Empty;
        public string Origin { get; set; } = string.Empty;
        public DateTime ReceivedAt { get; set; }
        public string EvidenceType { get; set; } = string.Empty;
        public string EvidenceUri { get; set; } = string.Empty;
        public Dictionary<string, string> Metadata { get; set; } = new();
    }

    public class AckApproval
    {
        public bool Required { get; set; }
        public List<ApproverSignature> Approvals { get; set; } = new();
        public int Threshold { get; set; }
        public bool ThresholdMet => Approvals.Count >= Threshold;
    }

    public class ApproverSignature
    {
        public string Approver { get; set; } = string.Empty;
        public string Signature { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
        public string Role { get; set; } = string.Empty;
    }

    // Request/Response DTOs

    public class CreateTxAckRequest
    {
        public string TxId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string Uetr { get; set; } = string.Empty;
        public string Trn { get; set; } = string.Empty;
        public string Sender { get; set; } = string.Empty;
        public string Beneficiary { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "ZAR";
    }

    public class SetBeneficiaryAckRequest
    {
        public string TxId { get; set; } = string.Empty;
        public string EvidenceHash { get; set; } = string.Empty;
        public string Signer { get; set; } = string.Empty;
        public AckMethod Method { get; set; }
        public AckEvidence Evidence { get; set; } = new();
    }

    public class ForceAckRequest
    {
        public string TxId { get; set; } = string.Empty;
        public string EvidenceHash { get; set; } = string.Empty;
        public string Operator { get; set; } = string.Empty;
        public string Reason { get; set; } = string.Empty;
        public List<ApproverSignature> Approvals { get; set; } = new();
        public AckEvidence Evidence { get; set; } = new();
    }

    public class BeneficiaryAckResult
    {
        public bool Success { get; set; }
        public string TxId { get; set; } = string.Empty;
        public string TransactionHash { get; set; } = string.Empty;
        public string AuditId { get; set; } = string.Empty;
        public string EvidenceHash { get; set; } = string.Empty;
        public AckMethod Method { get; set; }
        public DateTime Timestamp { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class ForceAckResult
    {
        public bool Success { get; set; }
        public string TxId { get; set; } = string.Empty;
        public string TransactionHash { get; set; } = string.Empty;
        public string AuditId { get; set; } = string.Empty;
        public string EvidenceHash { get; set; } = string.Empty;
        public string ForcedBy { get; set; } = string.Empty;
        public List<string> Approvers { get; set; } = new();
        public DateTime Timestamp { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class AckStatusResult
    {
        public string TxId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string Uetr { get; set; } = string.Empty;
        public bool BeneficiaryAck { get; set; }
        public bool AckVisible { get; set; }
        public AckMethod Method { get; set; }
        public string AckSignedBy { get; set; } = string.Empty;
        public DateTime AckTimestamp { get; set; }
        public string EvidenceHash { get; set; } = string.Empty;
        public TxStatus TxStatus { get; set; }
    }

    // Policy and Approval Models

    public class ForceAckPolicyRequest
    {
        public string RequestId { get; set; } = string.Empty;
        public string TxId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string Operator { get; set; } = string.Empty;
        public string Reason { get; set; } = string.Empty;
        public string EvidenceUri { get; set; } = string.Empty;
        public string EvidenceHash { get; set; } = string.Empty;
        public DateTime RequestedAt { get; set; }
        public ForceAckPolicyStatus Status { get; set; } = ForceAckPolicyStatus.PENDING;
        public List<ApproverSignature> Approvals { get; set; } = new();
        public int RequiredApprovals { get; set; }
        public List<string> RequiredApprovers { get; set; } = new();
    }

    public enum ForceAckPolicyStatus
    {
        PENDING = 0,
        APPROVED = 1,
        REJECTED = 2,
        EXECUTED = 3,
        EXPIRED = 4
    }

    // Orchestrator Configuration

    public class AckOrchestratorConfig
    {
        public int WaitTimeoutSeconds { get; set; } = 1800; // 30 minutes
        public int RetryCount { get; set; } = 3;
        public int RetryIntervalSeconds { get; set; } = 300; // 5 minutes
        public int EscalateToOperatorAfter { get; set; } = 2;
        public ForceAckPolicyConfig ForcePolicy { get; set; } = new();
        public KoreChainConfig KoreChain { get; set; } = new();
    }

    public class ForceAckPolicyConfig
    {
        public int RequiredApprovals { get; set; } = 2;
        public List<string> Approvers { get; set; } = new()
        {
            "compliance@korechain.cloud",
            "ops-lead@korechain.cloud",
            "legal@korechain.cloud"
        };
        public int ApprovalExpiryHours { get; set; } = 24;
        public bool RequireEmergencyKeyFor3of3 { get; set; } = true;
    }

    public class KoreChainConfig
    {
        public string RpcUrl { get; set; } = "https://korechain.node:8545";
        public string PolicyEngineAddress { get; set; } = string.Empty;
        public string TxAckContractAddress { get; set; } = string.Empty;
    }

    // Events for indexing

    public class BeneficiaryAckSetEvent
    {
        public string TxId { get; set; } = string.Empty;
        public string Signer { get; set; } = string.Empty;
        public string EvidenceHash { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
        public AckMethod Method { get; set; }
        public string TransactionHash { get; set; } = string.Empty;
        public long BlockNumber { get; set; }
    }

    public class BeneficiaryAckForcedEvent
    {
        public string TxId { get; set; } = string.Empty;
        public string ForcedBy { get; set; } = string.Empty;
        public string EvidenceHash { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
        public List<string> Approvers { get; set; } = new();
        public string TransactionHash { get; set; } = string.Empty;
        public long BlockNumber { get; set; }
    }
}
