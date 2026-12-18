using OmniView.Core.Models;

namespace OmniView.Reports;

/// <summary>
/// Comprehensive transaction report data including all required sections.
/// </summary>
public sealed class TransactionReportData
{
    /// <summary>
    /// The KoreNet transaction.
    /// </summary>
    public KoreTransaction Transaction { get; set; } = new();

    /// <summary>
    /// The corresponding visibility record.
    /// </summary>
    public VisibilityRecord? VisibilityRecord { get; set; }

    /// <summary>
    /// KoreLedger anchor reference ID.
    /// </summary>
    public string? LedgerAnchorRef { get; set; }

    /// <summary>
    /// KoreChain anchor hash/transaction ID.
    /// </summary>
    public string? KoreChainAnchorHash { get; set; }

    /// <summary>
    /// KRPT events associated with this transaction.
    /// </summary>
    public List<KrptEventInfo> KrptEvents { get; set; } = new();

    /// <summary>
    /// Hummingbird trace data at various levels.
    /// </summary>
    public List<TraceInfo> HummingbirdTraces { get; set; } = new();

    /// <summary>
    /// SniffSniff trace data at various levels.
    /// </summary>
    public List<TraceInfo> SniffSniffTraces { get; set; } = new();

    /// <summary>
    /// Deep ledger trace data.
    /// </summary>
    public List<TraceInfo> DeepLedgerTraces { get; set; } = new();

    /// <summary>
    /// Deep downstream trace data.
    /// </summary>
    public List<TraceInfo> DeepDownstreamTraces { get; set; } = new();

    /// <summary>
    /// Sender ledger entries.
    /// </summary>
    public List<LedgerEntry> SenderLedger { get; set; } = new();

    /// <summary>
    /// Receiver ledger entries.
    /// </summary>
    public List<LedgerEntry> ReceiverLedger { get; set; } = new();

    /// <summary>
    /// AML compliance information.
    /// </summary>
    public AmlComplianceInfo? AmlCompliance { get; set; }

    /// <summary>
    /// Compliance certificate information.
    /// </summary>
    public ComplianceCertificateInfo? ComplianceCertificate { get; set; }

    /// <summary>
    /// PID codes for the transaction.
    /// </summary>
    public PidCodeInfo? PidCodes { get; set; }

    /// <summary>
    /// Release codes for the transaction.
    /// </summary>
    public ReleaseCodeInfo? ReleaseCodes { get; set; }

    /// <summary>
    /// MT103 message content.
    /// </summary>
    public string? Mt103Message { get; set; }

    /// <summary>
    /// PACS.008 message content.
    /// </summary>
    public string? Pacs008Message { get; set; }

    /// <summary>
    /// LICK authentication level used.
    /// </summary>
    public string? LickLevel { get; set; }

    /// <summary>
    /// LICK signature.
    /// </summary>
    public string? LickSignature { get; set; }

    /// <summary>
    /// Digital notarization signatories.
    /// </summary>
    public List<SignatoryInfo> Signatories { get; set; } = new();

    /// <summary>
    /// Report generation timestamp.
    /// </summary>
    public DateTime GeneratedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// KRPT event information.
/// </summary>
public sealed class KrptEventInfo
{
    public string Name { get; set; } = string.Empty;
    public string Severity { get; set; } = "info";
    public DateTime RaisedAtUtc { get; set; }
    public string PayloadSummary { get; set; } = string.Empty;
}

/// <summary>
/// Trace information for various trace types.
/// </summary>
public sealed class TraceInfo
{
    public string TraceType { get; set; } = string.Empty;
    public int Level { get; set; }
    public DateTime TimestampUtc { get; set; }
    public string Details { get; set; } = string.Empty;
    public string? RoutingPath { get; set; }
    public string? IntermediaryBanks { get; set; }
    public string? Status { get; set; }
}

/// <summary>
/// Ledger entry information.
/// </summary>
public sealed class LedgerEntry
{
    public string EntryType { get; set; } = string.Empty; // Debit or Credit
    public decimal Amount { get; set; }
    public string Currency { get; set; } = string.Empty;
    public string AccountNumber { get; set; } = string.Empty;
    public string AccountName { get; set; } = string.Empty;
    public string Reference { get; set; } = string.Empty;
    public DateTime PostedAtUtc { get; set; }
    public bool IsVerified { get; set; }
}

/// <summary>
/// AML compliance information.
/// </summary>
public sealed class AmlComplianceInfo
{
    public bool ScreeningPassed { get; set; }
    public DateTime ScreenedAtUtc { get; set; }
    public string ScreeningProvider { get; set; } = string.Empty;
    public string RiskLevel { get; set; } = "Low";
    public List<string> Flags { get; set; } = new();
    public string? SanctionsCheckResult { get; set; }
    public string? PepCheckResult { get; set; }
}

/// <summary>
/// Compliance certificate information.
/// </summary>
public sealed class ComplianceCertificateInfo
{
    public string CertificateNumber { get; set; } = string.Empty;
    public DateTime IssuedAtUtc { get; set; }
    public string IssuedBy { get; set; } = string.Empty;
    public string ComplianceFramework { get; set; } = string.Empty; // Basel III, FATF, etc.
    public bool IsValid { get; set; }
}

/// <summary>
/// PID code information.
/// </summary>
public sealed class PidCodeInfo
{
    public string PrimaryPid { get; set; } = string.Empty;
    public string SecondaryPid { get; set; } = string.Empty;
    public string? TertiaryPid { get; set; }
}

/// <summary>
/// Release code information.
/// </summary>
public sealed class ReleaseCodeInfo
{
    public string? CertificateHash { get; set; }
    public string? SettlementTransactionId { get; set; }
    public string? ReleaseId { get; set; }
    public string? ComplianceCertificateNumber { get; set; }
    public string? VerificationHash { get; set; }
}

/// <summary>
/// Digital signatory information.
/// </summary>
public sealed class SignatoryInfo
{
    public string Name { get; set; } = string.Empty;
    public string Title { get; set; } = string.Empty;
    public DateTime SignedAtUtc { get; set; }
    public string? SignatureHash { get; set; }
}

/// <summary>
/// Interface for generating comprehensive transaction PDF reports.
/// Reports include all required sections: transaction details, beneficiary info,
/// visibility snapshot, anchoring info, KRPT trace, traces (hummingbird, sniff sniff,
/// deep ledger, downstream), ledgers, AML compliance, and digital notarization.
/// </summary>
public interface ITransactionReportGenerator
{
    /// <summary>
    /// Generates a comprehensive PDF report for a single transaction.
    /// </summary>
    /// <param name="transactionId">The transaction ID.</param>
    /// <param name="ct">Cancellation token.</param>
    /// <returns>The PDF as a byte array.</returns>
    Task<byte[]> GeneratePdfAsync(Guid transactionId, CancellationToken ct = default);

    /// <summary>
    /// Generates a comprehensive PDF report from pre-loaded report data.
    /// </summary>
    /// <param name="reportData">The report data.</param>
    /// <param name="ct">Cancellation token.</param>
    /// <returns>The PDF as a byte array.</returns>
    Task<byte[]> GeneratePdfAsync(TransactionReportData reportData, CancellationToken ct = default);

    /// <summary>
    /// Generates a batch of PDF reports as a ZIP file.
    /// </summary>
    /// <param name="transactionIds">The transaction IDs.</param>
    /// <param name="ct">Cancellation token.</param>
    /// <returns>The ZIP file as a byte array.</returns>
    Task<byte[]> GenerateBatchPdfZipAsync(IEnumerable<Guid> transactionIds, CancellationToken ct = default);

    /// <summary>
    /// Loads report data for a transaction.
    /// </summary>
    /// <param name="transactionId">The transaction ID.</param>
    /// <param name="ct">Cancellation token.</param>
    /// <returns>The report data.</returns>
    Task<TransactionReportData?> LoadReportDataAsync(Guid transactionId, CancellationToken ct = default);
}
