using System;
using System.ComponentModel.DataAnnotations;

namespace KoreNet.API.Models
{
    public class ApprovalRequest
    {
        [Key] public string RequestId { get; set; } = Guid.NewGuid().ToString();
        public string PaymentId { get; set; } = string.Empty;
        public string PaymentType { get; set; } = string.Empty;
        public double Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string FromVaultId { get; set; } = string.Empty;
        public string ToAddress { get; set; } = string.Empty;
        public string InitiatedBy { get; set; } = string.Empty;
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
        public string RuleId { get; set; } = Guid.NewGuid().ToString();
        public string PaymentType { get; set; } = string.Empty;
        public double MinAmount { get; set; } = 0;
        public double MaxAmount { get; set; } = double.MaxValue;
        public string Currency { get; set; } = string.Empty;
        public string[] RequiredApprovers { get; set; } = Array.Empty<string>();
        public int RequiredApprovalCount { get; set; } = 2;
        public int ExpirationHours { get; set; } = 24;
        public bool IsActive { get; set; } = true;
        public string Description { get; set; } = string.Empty;
    }

    public class PaymentInitiationRequest
    {
        public string PaymentType { get; set; } = string.Empty;
        public double Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string FromVaultId { get; set; } = string.Empty;
        public string ToAddress { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
        public string Metadata { get; set; } = string.Empty;
    }

    public class ApprovalVoteRequest
    {
        public string RequestId { get; set; } = string.Empty;
        public VoteDecision Decision { get; set; }
        public string Reason { get; set; } = string.Empty;
    }

    public class ApprovalNotification
    {
        public string NotificationId { get; set; } = Guid.NewGuid().ToString();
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
