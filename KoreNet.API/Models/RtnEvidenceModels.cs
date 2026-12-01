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
    /// Bank-rail transfer registration for RTN evidence correlation. Bank-agent
    /// nodes POST this before terminal evidence so the settlement-callback
    /// resolver can match the transfer instead of failing closed on 404.
    /// Idempotent on <see cref="InstructionId"/> (stored as TransferId).
    /// </summary>
    public class RtnTransferRegistrationRequest
    {
        /// <summary>Stable instruction identifier — becomes the transfer's TransferId.</summary>
        public string InstructionId { get; set; } = string.Empty;
        public string? Uetr { get; set; }
        public string? KoreId { get; set; }
        public string? EndToEndId { get; set; }
        public string? BankCode { get; set; }
        public string? BankId { get; set; }
        public string? NodeId { get; set; }
        public string? CounterpartyBankCode { get; set; }
        public string? ProviderReference { get; set; }
        public string? CorrelationId { get; set; }
        public decimal? Amount { get; set; }
        public string? Currency { get; set; }
        public DateTimeOffset? ObservedAt { get; set; }
    }

/* Duplicate types removed: PostingAcceptanceAck / EarlyAckReleaseResult / BankLegDispatchResult
       are consolidated in EscrowSettlementModels.cs (union of both merged shapes). */

}
