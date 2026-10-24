using System;
using System.ComponentModel.DataAnnotations;

namespace KoreNet.API.Models
{
    public class ApprovalRequest
    {
        [Key] public string RequestId { get; set; } = string.Empty;
        public string PaymentId { get; set; } = string.Empty;
        public string PaymentType { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string FromVaultId { get; set; } = string.Empty;
        public string ToAddress { get; set; } = string.Empty;
        public string InitiatedBy { get; set; } = string.Empty;
        public decimal? ApprovalAmountZar { get; set; }
        public string ApprovalBand { get; set; } = string.Empty;
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
        public ApprovalStatus Status { get; set; } = ApprovalStatus.Pending;
        public string[] RequiredApprovers { get; set; } = Array.Empty<string>();
        public int RequiredApprovalCount { get; set; } = 2;
        public ApprovalVote[] Votes { get; set; } = Array.Empty<ApprovalVote>();
        public DateTime? ExpiresAt { get; set; }
        public string Metadata { get; set; } = string.Empty;
    }

    public class ApprovalVote
    {
        public string VoterId { get; set; } = string.Empty;
        public string VoterUsername { get; set; } = string.Empty;
        public VoteDecision Decision { get; set; }
        public string Signature { get; set; } = string.Empty;
        public string PublicKey { get; set; } = string.Empty;
        public string ApprovalRole { get; set; } = string.Empty;
        public DateTime VotedAt { get; set; } = DateTime.UtcNow;
        public string Reason { get; set; } = string.Empty;
    }

    public enum ApprovalStatus
    {
        Pending,
        Approved,
        Rejected,
        Expired,
        Executed
    }

    public enum VoteDecision
    {
        Approve,
        Reject,
        Abstain
    }

    public class ApprovalRule
    {
        public string RuleId { get; set; } = string.Empty;
        public string PaymentType { get; set; } = string.Empty;
        public decimal MinAmount { get; set; } = 0;
        public decimal MaxAmount { get; set; } = decimal.MaxValue;
        public string Currency { get; set; } = string.Empty;
        public string[] RequiredApprovers { get; set; } = Array.Empty<string>();
        public int RequiredApprovalCount { get; set; } = 2;
        public int ExpirationHours { get; set; } = 24;
        public bool IsActive { get; set; } = true;
        public string Description { get; set; } = string.Empty;
    }


    public class ApprovalVoteRequest
    {
        public string RequestId { get; set; } = string.Empty;
        public VoteDecision Decision { get; set; }
        public string Reason { get; set; } = string.Empty;
    }

    /// <summary>
    /// Maker request for a single crypto withdrawal. Creates a Pending approval only; nothing
    /// is sent until a checker other than the maker approves it and the exact vault (or exchange
    /// account), asset, amount, destination and venue are presented to the withdrawal endpoint.
    /// </summary>
    public class CryptoWithdrawalApprovalCreateRequest
    {
        public string VaultId { get; set; } = string.Empty;
        public string Cryptocurrency { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string DestinationAddress { get; set; } = string.Empty;
        public string? Network { get; set; }
        public string? Reason { get; set; }

        /// <summary>
        /// Where the withdrawal will be sent: "vault" (default, Fabric relay) or "spectracoin"
        /// (exchange account; <see cref="VaultId"/> is the SpectraCoin account id and
        /// <see cref="Network"/> is required and bound by the gate).
        /// </summary>
        public string? Venue { get; set; }
    }

    /// <summary>
    /// Request to create a mandatory per-payment approval for a force-settle action. Keyed by
    /// the settlement PaymentId (koreId) so the force-settle executor can find it. Never
    /// auto-approves. Approver identities are supplied by the caller — never fabricated.
    /// </summary>
    public class PaymentApprovalCreateRequest
    {
        public string PaymentId { get; set; } = string.Empty;   // == settlement koreId
        public string? Uetr { get; set; }
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string BeneficiaryAccount { get; set; } = string.Empty;
        public string FromVaultId { get; set; } = string.Empty;
        public string[] RequiredApprovers { get; set; } = Array.Empty<string>();
        public int RequiredApprovalCount { get; set; } = 2;
        public int ExpirationHours { get; set; } = 24;
    }

    /// <summary>
    /// Authenticated KoreBank user request. Creates checker review only and never
    /// posts a ledger transaction or invokes a payment rail.
    /// </summary>
    public class KoreBankTransferReviewRequest
    {
        public string? SourceAccountId { get; set; }
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public decimal ApprovalAmountZar { get; set; }
        public decimal FxRateToZar { get; set; }
        public string BeneficiaryAccount { get; set; } = string.Empty;
        public string BeneficiaryName { get; set; } = string.Empty;
        public string Originator { get; set; } = string.Empty;
        public string Rail { get; set; } = string.Empty;
        public string Reference { get; set; } = string.Empty;
        public string? SwiftBic { get; set; }
    }

    public class ApprovalNotification
    {
        public string NotificationId { get; set; } = string.Empty;
        public string RequestId { get; set; } = string.Empty;
        public string RecipientUserId { get; set; } = string.Empty;
        public string RecipientUsername { get; set; } = string.Empty;
        public string NotificationType { get; set; } = string.Empty;
        public string Title { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
        public bool IsRead { get; set; } = false;
        public string ActionUrl { get; set; } = string.Empty;
    }
}
