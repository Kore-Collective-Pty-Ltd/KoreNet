using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using MLG.AnomalyHunt.Module.Models;
using MLG.AnomalyHunt.Module.Entities;

namespace MLG.AnomalyHunt.Module.Ingestion
{
    /// <summary>
    /// Interface for data ingestion adapters
    /// Supports multiple data source types: CSV statements, PDF statements, SWIFT gpi, Fedwire, ACH, internal events
    /// </summary>
    public interface IIngestionAdapter
    {
        /// <summary>
        /// Adapter identifier
        /// </summary>
        string AdapterId { get; }

        /// <summary>
        /// Supported source type
        /// </summary>
        string SourceType { get; }

        /// <summary>
        /// Supported bank codes (empty = all banks)
        /// </summary>
        IReadOnlyList<string> SupportedBankCodes { get; }

        /// <summary>
        /// Check if adapter can handle the given source
        /// </summary>
        bool CanHandle(string bankCode, string sourceType, string sourcePath);

        /// <summary>
        /// Ingest data from source
        /// </summary>
        Task<IngestionResult> IngestAsync(IngestionRequest request, CancellationToken ct = default);

        /// <summary>
        /// Validate source before ingestion
        /// </summary>
        Task<SourceValidationResult> ValidateSourceAsync(string sourcePath, CancellationToken ct = default);
    }

    /// <summary>
    /// Source validation result
    /// </summary>
    public class SourceValidationResult
    {
        public bool IsValid { get; set; }
        public string? ErrorMessage { get; set; }
        public int? EstimatedRecordCount { get; set; }
        public DateTime? DataStartDate { get; set; }
        public DateTime? DataEndDate { get; set; }
        public Dictionary<string, object>? Metadata { get; set; }
    }

    /// <summary>
    /// Parsed transaction record from ingestion
    /// </summary>
    public class ParsedTransactionRecord
    {
        public string? ExternalId { get; set; }
        public string BankCode { get; set; } = string.Empty;
        public string? AccountNumber { get; set; }
        public string? AccountToken { get; set; }
        public string Direction { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public DateTime? ValueDate { get; set; }
        public DateTime? BookingDate { get; set; }
        public string? Narrative { get; set; }
        public string? CounterpartyName { get; set; }
        public string? CounterpartyAccount { get; set; }
        public string? CounterpartySwift { get; set; }
        public string? UETR { get; set; }
        public string? IMAD { get; set; }
        public string? OMAD { get; set; }
        public string? ACHTraceNumber { get; set; }
        public string? SEPAEndToEndId { get; set; }
        public string? InternalTxnId { get; set; }
        public string? MT103Reference { get; set; }
        public string? PACS008MsgId { get; set; }
        public string? TransactionStatus { get; set; }
        public Dictionary<string, string>? AdditionalReferences { get; set; }
        public Dictionary<string, object>? RawData { get; set; }
        public string? RawPayloadHash { get; set; }
        public string? SourceFile { get; set; }
        public int? SourceLineNumber { get; set; }
    }

    /// <summary>
    /// Parsed status event from ingestion
    /// </summary>
    public class ParsedStatusEvent
    {
        public string? TransactionReference { get; set; }
        public string Source { get; set; } = string.Empty;
        public string EventType { get; set; } = string.Empty;
        public DateTime EventTimeUtc { get; set; }
        public string? GpiStatus { get; set; }
        public string? BankInternalStatus { get; set; }
        public Dictionary<string, object>? EventData { get; set; }
        public string? RawPayloadHash { get; set; }
        public string? RawPayloadLocation { get; set; }
    }

    /// <summary>
    /// Parsed credit event from ingestion
    /// </summary>
    public class ParsedCreditEvent
    {
        public string? TransactionReference { get; set; }
        public DateTime CreditTimeUtc { get; set; }
        public string CreditType { get; set; } = string.Empty;
        public string Source { get; set; } = string.Empty;
        public decimal? Amount { get; set; }
        public string? Currency { get; set; }
        public bool IsProvisional { get; set; }
        public bool IsSuspense { get; set; }
        public bool IsPosted { get; set; }
        public bool IsGpiReceived { get; set; }
        public Dictionary<string, object>? CreditData { get; set; }
        public string? RawPayloadHash { get; set; }
        public string? RawPayloadLocation { get; set; }
    }

    /// <summary>
    /// Parsed rejection event from ingestion
    /// </summary>
    public class ParsedRejectionEvent
    {
        public string? TransactionReference { get; set; }
        public DateTime RejectTimeUtc { get; set; }
        public string? RejectCode { get; set; }
        public string? RejectReason { get; set; }
        public string Source { get; set; } = string.Empty;
        public string? RejectionType { get; set; }
        public Dictionary<string, object>? RejectionData { get; set; }
        public string? RawPayloadHash { get; set; }
        public string? RawPayloadLocation { get; set; }
    }

    /// <summary>
    /// Parsed notification from ingestion
    /// </summary>
    public class ParsedNotification
    {
        public string? TransactionReference { get; set; }
        public string? AccountReference { get; set; }
        public string Channel { get; set; } = string.Empty;
        public DateTime NotifyTimeUtc { get; set; }
        public string NotifyType { get; set; } = string.Empty;
        public string? MessageId { get; set; }
        public string? Subject { get; set; }
        public string? Sender { get; set; }
        public string? Recipient { get; set; }
        public string? EvidencePointer { get; set; }
        public Dictionary<string, object>? NotificationData { get; set; }
    }

    /// <summary>
    /// Batch ingestion result with parsed records
    /// </summary>
    public class BatchIngestionResult
    {
        public List<ParsedTransactionRecord> Transactions { get; set; } = new();
        public List<ParsedStatusEvent> StatusEvents { get; set; } = new();
        public List<ParsedCreditEvent> CreditEvents { get; set; } = new();
        public List<ParsedRejectionEvent> RejectionEvents { get; set; } = new();
        public List<ParsedNotification> Notifications { get; set; } = new();
        public List<string> Errors { get; set; } = new();
        public List<string> Warnings { get; set; } = new();
    }
}
