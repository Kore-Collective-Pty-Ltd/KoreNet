<<<<<<< HEAD
namespace KoreIdBankSettlement.Module.Models;

/// <summary>
/// Consolidated result of a force bank resettle/resync operation. Mirrors the
/// frontend ForceBankSettlementResponse contract. Every field is populated from a
/// REAL downstream response — never fabricated. Missing downstream data stays null.
/// </summary>
public sealed class ForceBankSettlementResponse
{
    public string KoreId { get; set; } = string.Empty;
    public string RequestedBy { get; set; } = string.Empty;
    public string BankRequestReference { get; set; } = string.Empty;
    public string IdempotencyKey { get; set; } = string.Empty;
    public string CorrelationId { get; set; } = string.Empty;
    public string? CausationId { get; set; }

    /// <summary>SUCCESS | FAILED | PARTIAL | PENDING | REJECTED</summary>
    public string OverallStatus { get; set; } = "FAILED";

    public AccountResult Account { get; set; } = new();
    public SettlementResult Settlement { get; set; } = new();
    public ResyncResult Resync { get; set; } = new();
    public Pacs028Result Pacs028 { get; set; } = new();
    public BankAcknowledgementResult BankAcknowledgement { get; set; } = new();
    public ReconciliationResult Reconciliation { get; set; } = new();
    public AuditResult Audit { get; set; } = new();

    public List<SettlementError> Errors { get; set; } = new();
}

public sealed class AccountResult
{
    public bool Resolved { get; set; }
    public string AccountIdentifierMasked { get; set; } = string.Empty;
    public string BankName { get; set; } = string.Empty;
    /// <summary>Downstream eligibility verdict for settlement (real).</summary>
    public bool Eligible { get; set; }
    public string? Uetr { get; set; }
    public string? Currency { get; set; }
    public string? BankBic { get; set; }
    public string? CanonicalDisplayId { get; set; }
    public string? KoreIdType { get; set; }
    public string? ResolutionSource { get; set; }
}

public sealed class SettlementResult
{
    public string Status { get; set; } = "NOT_EXECUTED";
    public string? TimestampUtc { get; set; }
    public string? Amount { get; set; }
    public string? Currency { get; set; }
    public string? SettlementReference { get; set; }
    public string? BankSearchableReference { get; set; }
    public string? CorrelationId { get; set; }
    public object? RawResponse { get; set; }
}

public sealed class ResyncResult
{
    public string Status { get; set; } = "NOT_EXECUTED";
    public string? TimestampUtc { get; set; }
    public string? TargetAccountMasked { get; set; }
    public string? CorrelationId { get; set; }
    public object? RawResponse { get; set; }
}

public sealed class Pacs028Result
{
    public string Status { get; set; } = "NOT_SUBMITTED";
    public bool Supported { get; set; }
    public string? MessageId { get; set; }
    public string? InvestigationReference { get; set; }
    public string? TimestampUtc { get; set; }
    public string? BankOrNetworkResponse { get; set; }
    public object? RawResponse { get; set; }
}

public sealed class BankAcknowledgementResult
{
    public string Status { get; set; } = "NOT_CAPTURED";
    public string? TimestampUtc { get; set; }
    public string? BankReference { get; set; }
    public string? BankSearchableReference { get; set; }
    public string? ResponseCode { get; set; }
    public string? ResponseMessage { get; set; }
    public object? RawBankIssuedResponse { get; set; }
}

public sealed class ReconciliationResult
{
    public string Status { get; set; } = "NOT_RECONCILED";
    public string? PaymentConfirmationStatus { get; set; }
    public string? ConfirmationReference { get; set; }
    public string? ConfirmationTimestampUtc { get; set; }
    public string? MatchResult { get; set; }
    public string? MatchedAmount { get; set; }
    public string? MatchedCurrency { get; set; }
    public string? ExceptionReason { get; set; }
    /// <summary>True when a pending row was inserted into the PCR pending source.</summary>
    public bool PendingRowInserted { get; set; }
    public object? RawResponse { get; set; }
}

public sealed class AuditResult
{
    public string? AuditRecordId { get; set; }
    public string? ImmutableEventId { get; set; }
    public string RequestTimestampUtc { get; set; } = string.Empty;
    public string? CompletionTimestampUtc { get; set; }
    /// <summary>Records whether the Omega777 sovereign override posture was active.</summary>
    public bool SovereignOverrideApplied { get; set; }
    public string? SovereignAuthorityTier { get; set; }
}

public sealed class SettlementError
{
    public string Step { get; set; } = string.Empty;
    public string Code { get; set; } = string.Empty;
    public string Message { get; set; } = string.Empty;
    public object? RawResponse { get; set; }
}

/// <summary>Bank-issued confirmation / slip retrieval result. Real, never fabricated.</summary>
public sealed class BankConfirmationSlipResult
{
    public string KoreId { get; set; } = string.Empty;
    public string CorrelationId { get; set; } = string.Empty;
    public string Status { get; set; } = "NOT_FOUND";
    public string? BankReference { get; set; }
    public string? BankSearchableReference { get; set; }
    public string? SettlementReference { get; set; }
    public string? ConfirmationTimestampUtc { get; set; }
    /// <summary>MIME type of the returned slip document, e.g. application/pdf.</summary>
    public string? DocumentContentType { get; set; }
    /// <summary>Base64 of the bank-issued slip document when the bank returned one.</summary>
    public string? DocumentBase64 { get; set; }
    public object? RawBankIssuedResponse { get; set; }
    public bool SovereignOverrideApplied { get; set; }
}
=======
namespace KoreIdBankSettlement.Module.Models;

/// <summary>
/// Consolidated result of a force bank resettle/resync operation. Mirrors the
/// frontend ForceBankSettlementResponse contract. Every field is populated from a
/// REAL downstream response — never fabricated. Missing downstream data stays null.
/// </summary>
public sealed class ForceBankSettlementResponse
{
    public string KoreId { get; set; } = string.Empty;
    public string RequestedBy { get; set; } = string.Empty;
    public string BankRequestReference { get; set; } = string.Empty;
    public string IdempotencyKey { get; set; } = string.Empty;
    public string CorrelationId { get; set; } = string.Empty;
    public string? CausationId { get; set; }

    /// <summary>SUCCESS | FAILED | PARTIAL | PENDING | REJECTED</summary>
    public string OverallStatus { get; set; } = "FAILED";

    public AccountResult Account { get; set; } = new();
    public SettlementResult Settlement { get; set; } = new();
    public ResyncResult Resync { get; set; } = new();
    public Pacs028Result Pacs028 { get; set; } = new();
    public BankAcknowledgementResult BankAcknowledgement { get; set; } = new();
    public ReconciliationResult Reconciliation { get; set; } = new();
    public AuditResult Audit { get; set; } = new();

    public List<SettlementError> Errors { get; set; } = new();
}

public sealed class AccountResult
{
    public bool Resolved { get; set; }
    public string AccountIdentifierMasked { get; set; } = string.Empty;
    public string BankName { get; set; } = string.Empty;
    /// <summary>Downstream eligibility verdict for settlement (real).</summary>
    public bool Eligible { get; set; }
    public string? Uetr { get; set; }
    public string? Currency { get; set; }
    public string? BankBic { get; set; }
    public string? CanonicalDisplayId { get; set; }
    public string? KoreIdType { get; set; }
    public string? ResolutionSource { get; set; }
}

public sealed class SettlementResult
{
    public string Status { get; set; } = "NOT_EXECUTED";
    public string? TimestampUtc { get; set; }
    public string? Amount { get; set; }
    public string? Currency { get; set; }
    public string? SettlementReference { get; set; }
    public string? BankSearchableReference { get; set; }
    public string? CorrelationId { get; set; }
    public object? RawResponse { get; set; }
}

public sealed class ResyncResult
{
    public string Status { get; set; } = "NOT_EXECUTED";
    public string? TimestampUtc { get; set; }
    public string? TargetAccountMasked { get; set; }
    public string? CorrelationId { get; set; }
    public object? RawResponse { get; set; }
}

public sealed class Pacs028Result
{
    public string Status { get; set; } = "NOT_SUBMITTED";
    public bool Supported { get; set; }
    public string? MessageId { get; set; }
    public string? InvestigationReference { get; set; }
    public string? TimestampUtc { get; set; }
    public string? BankOrNetworkResponse { get; set; }
    public object? RawResponse { get; set; }
}

public sealed class BankAcknowledgementResult
{
    public string Status { get; set; } = "NOT_CAPTURED";
    public string? TimestampUtc { get; set; }
    public string? BankReference { get; set; }
    public string? BankSearchableReference { get; set; }
    public string? ResponseCode { get; set; }
    public string? ResponseMessage { get; set; }
    public object? RawBankIssuedResponse { get; set; }
}

public sealed class ReconciliationResult
{
    public string Status { get; set; } = "NOT_RECONCILED";
    public string? PaymentConfirmationStatus { get; set; }
    public string? ConfirmationReference { get; set; }
    public string? ConfirmationTimestampUtc { get; set; }
    public string? MatchResult { get; set; }
    public string? MatchedAmount { get; set; }
    public string? MatchedCurrency { get; set; }
    public string? ExceptionReason { get; set; }
    /// <summary>True when a pending row was inserted into the PCR pending source.</summary>
    public bool PendingRowInserted { get; set; }
    public object? RawResponse { get; set; }
}

public sealed class AuditResult
{
    public string? AuditRecordId { get; set; }
    public string? ImmutableEventId { get; set; }
    public string RequestTimestampUtc { get; set; } = string.Empty;
    public string? CompletionTimestampUtc { get; set; }
    /// <summary>Records whether the Omega777 sovereign override posture was active.</summary>
    public bool SovereignOverrideApplied { get; set; }
    public string? SovereignAuthorityTier { get; set; }
}

public sealed class SettlementError
{
    public string Step { get; set; } = string.Empty;
    public string Code { get; set; } = string.Empty;
    public string Message { get; set; } = string.Empty;
    public object? RawResponse { get; set; }
}

/// <summary>Bank-issued confirmation / slip retrieval result. Real, never fabricated.</summary>
public sealed class BankConfirmationSlipResult
{
    public string KoreId { get; set; } = string.Empty;
    public string CorrelationId { get; set; } = string.Empty;
    public string Status { get; set; } = "NOT_FOUND";
    public string? BankReference { get; set; }
    public string? BankSearchableReference { get; set; }
    public string? SettlementReference { get; set; }
    public string? ConfirmationTimestampUtc { get; set; }
    /// <summary>MIME type of the returned slip document, e.g. application/pdf.</summary>
    public string? DocumentContentType { get; set; }
    /// <summary>Base64 of the bank-issued slip document when the bank returned one.</summary>
    public string? DocumentBase64 { get; set; }
    public object? RawBankIssuedResponse { get; set; }
    public bool SovereignOverrideApplied { get; set; }
}
>>>>>>> origin/main
