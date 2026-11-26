using System;

namespace KoreNet.API.Models
{
    /// <summary>
    /// Canonical Rail Termination Node (RTN) evidence callback envelope.
    /// Bank agents / member nodes POST this to api/settlement/callback/rtn.
    /// </summary>
    public class RtnEvidenceCallbackRequest
    {
        /// <summary>Evidence class: CREDIT_EVIDENCE, RTN_CREDIT_EVIDENCE, REJECTION, POSTING_ACCEPTED, EARLY_ACK, RTN_EARLY_ACK, STATUS_UPDATE, DEBIT_ADVICE.</summary>
        public string RtnClass { get; set; } = string.Empty;
        public string? InstructionId { get; set; }
        public string? KoreId { get; set; }
        public string? Uetr { get; set; }
        public string? EndToEndId { get; set; }
        public string? BankCode { get; set; }
        public string? BankId { get; set; }
        public string? NodeId { get; set; }
        public string? ProviderReference { get; set; }
        public string? UpstreamDigest { get; set; }
        public string? CorrelationId { get; set; }
        public string? ErrorMessage { get; set; }
        public decimal? Amount { get; set; }
        public string? Currency { get; set; }
        public DateTimeOffset? ObservedAt { get; set; }
    }

    /// <summary>
    /// Verified bank posting-acceptance acknowledgement — early authority evidence,
    /// never terminal on its own.
    /// </summary>
    public class PostingAcceptanceAck
    {
        public string? InstructionId { get; set; }
        public string? KoreId { get; set; }
        public string? Uetr { get; set; }
        public string? BankId { get; set; }
        public string? BankCode { get; set; }
        public string? NodeId { get; set; }
        public string? AcceptanceReference { get; set; }
        public string? UpstreamDigest { get; set; }
        public string? CorrelationId { get; set; }
        public DateTimeOffset ObservedAt { get; set; } = DateTimeOffset.UtcNow;
    }

    /// <summary>Outcome of a gated escrow release attempt triggered by a verified early ACK.</summary>
    public class EarlyAckReleaseResult
    {
        public string EscrowId { get; set; } = string.Empty;
        public bool Released { get; set; }
        public string? Reason { get; set; }
    }

    /// <summary>Result of dispatching the bank leg of an escrow settlement.</summary>
    public class BankLegDispatchResult
    {
        public string EscrowId { get; set; } = string.Empty;
        public bool Dispatched { get; set; }
        public string? ProviderReference { get; set; }
        public string? Uetr { get; set; }
        public string? Reason { get; set; }
    }
}
