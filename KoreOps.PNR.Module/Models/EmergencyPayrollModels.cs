using System.Text.Json.Serialization;

namespace KoreOps.PNR.Module.Models;

public sealed record EmergencyPayrollApprovalRef(string AuthorityRef, string ApprovalStatement, DateTime ApprovedAtUtc);

public enum EmergencyPayrollPhase
{
    Halted,
    TicketCreated,
    AwaitingApproval,
    Approved,
    Mt199Sent,
    AckReceived,
    Executing,
    Executed,
    Verified
}

public enum EmergencyPayrollPaymentStatus
{
    Pending,
    Hold,
    Sent,
    Acked,
    Rejected
}

public enum EmergencyPayrollRail
{
    Eft,
    Pacs008
}

public sealed class EmergencyPayrollInitiateRequest
{
    public required string BatchName { get; init; }
    public required string EncryptedRosterPath { get; init; }
    public string? PayslipBundleRef { get; init; }
    public string? PayrollSummaryPath { get; init; }
    public DateOnly? PayrollRunDate { get; init; }
    public string CeoNotified { get; init; } = "";
    public bool ConfirmTeamsVisibilityPosted { get; init; }
    public string? TeamsPostReference { get; init; }
}

public sealed class EmergencyPayrollApproveRequest
{
    public required string ApprovedBy { get; init; }
    public required string ApprovalStatement { get; init; }
}

public sealed class EmergencyPayrollMt199AckRequest
{
    public string? AckReference { get; init; }
    public string? AcknowledgedBy { get; init; }
    public string? CorridorRuleNote { get; init; }
    public bool BypassAckWithCorridorRule { get; init; }
}

public sealed class EmergencyPayrollPayslipDeliveryRequest
{
    public required string DeliveryMethod { get; init; }
    public int SuccessCount { get; init; }
    public IReadOnlyList<string>? ExceptionEmails { get; init; }
    public string? PortalReference { get; init; }
    public IReadOnlyList<string>? EncryptedEmailMessageIds { get; init; }
}

public sealed class EmergencyPayrollRosterLine
{
    public required string BeneficiaryId { get; init; }
    [JsonNumberHandling(JsonNumberHandling.AllowReadingFromString)]
    public decimal Amount { get; init; }
    public required string Currency { get; init; }
    public string Country { get; init; } = "ZA";
    public string? SsiRef { get; init; }
    public string? Bic { get; init; }
    public string? BankBranch { get; init; }
    public string? Email { get; init; }
    public EmergencyPayrollRail Rail { get; init; }
    public string? DestinationAccountNumber { get; init; }
    public string? DestinationAccountHolder { get; init; }
    public string? DestinationBranchCode { get; init; }
    public string? DestinationBankName { get; init; }
}

public sealed class EmergencyPayrollRosterFile
{
    public List<EmergencyPayrollRosterLine> Employees { get; init; } = new();
}

public sealed record EmergencyPayrollPaymentLine
{
    public required string BeneficiaryId { get; init; }
    public decimal Amount { get; init; }
    public required string Currency { get; init; }
    public EmergencyPayrollRail Rail { get; init; }
    public string? MaskedBankRef { get; init; }
    public string? SsiRef { get; init; }
    public string? DestinationAccountNumber { get; init; }
    public string? DestinationAccountHolder { get; init; }
    public string? DestinationBranchCode { get; init; }
    public string? DestinationBankName { get; init; }
    public string? BeneficiaryBic { get; init; }
    public string? Mt199Reference { get; init; }
    public string? EftBatchReference { get; init; }
    public string? Uetr { get; init; }
    public EmergencyPayrollPaymentStatus Status { get; init; }
    public string? HoldReason { get; init; }
    public DateTime? SentAtUtc { get; init; }
}

public sealed record EmergencyPayrollRelease
{
    public required string TicketId { get; init; }
    public Guid CorrelationId { get; init; }
    public required string BatchName { get; init; }
    public DateOnly PayrollRunDate { get; init; }
    public required string PayrollRosterHash { get; init; }
    public int EmployeeCount { get; init; }
    public Dictionary<string, decimal> TotalAmountByCurrency { get; init; } = new();
    public string SourceAccountLabel { get; init; } = "Standard Bank Operational Account";
    public string SourceSsiRef { get; init; } = string.Empty;
    public string? CrmCaseId { get; init; }
    public bool CrmAnchored { get; init; }
    public EmergencyPayrollPhase Phase { get; init; }
    public string? HaltReason { get; init; }
    public string? ApprovedBy { get; init; }
    public DateTime? ApprovedAtUtc { get; init; }
    public List<EmergencyPayrollApprovalRef> ApprovalAuthorityRefs { get; init; } = new();
    public string? ProcessAcknowledgedBy { get; init; }
    public DateTime? ProcessAcknowledgedAtUtc { get; init; }
    public string? Mt199Text { get; init; }
    public string? Mt199Reference { get; init; }
    public DateTime? Mt199SentAtUtc { get; init; }
    public string? Mt199AckReference { get; init; }
    public DateTime? Mt199AckAtUtc { get; init; }
    public string? EftBatchReference { get; init; }
    public List<EmergencyPayrollPaymentLine> Payments { get; init; } = new();
    public List<string> TeamsVisibilityLog { get; init; } = new();
    public PayslipDeliveryRecord? PayslipDelivery { get; init; }
    public DateTime CreatedAtUtc { get; init; }
    public DateTime? VerifiedAtUtc { get; init; }
}

public sealed class PayslipDeliveryRecord
{
    public required string Method { get; init; }
    public int SuccessCount { get; init; }
    public IReadOnlyList<string> Exceptions { get; init; } = Array.Empty<string>();
    public string? PortalReference { get; init; }
    public IReadOnlyList<string> MessageIds { get; init; } = Array.Empty<string>();
    public DateTime RecordedAtUtc { get; init; }
}

public sealed class EmergencyPayrollOperationResult
{
    public bool Success { get; init; }
    public bool Halted { get; init; }
    public string? Error { get; init; }
    public string? TicketId { get; init; }
    public Guid? CorrelationId { get; init; }
    public EmergencyPayrollPhase Phase { get; init; }
    public string? TeamsMessage { get; init; }
    public string? NextAction { get; init; }
    public EmergencyPayrollRelease? Release { get; init; }
}

public sealed class EmergencyPayrollReportPack
{
    public required string TicketId { get; init; }
    public Guid CorrelationId { get; init; }
    public required EmergencyPayrollExecutionSummary Summary { get; init; }
    public IReadOnlyList<EmergencyPayrollPaymentLine> Register { get; init; } = Array.Empty<EmergencyPayrollPaymentLine>();
    public IReadOnlyList<string> QrPayloads { get; init; } = Array.Empty<string>();
}

public sealed class EmergencyPayrollExecutionSummary
{
    public int TotalProcessed { get; init; }
    public Dictionary<string, decimal> TotalValueByCurrency { get; init; } = new();
    public int EftCount { get; init; }
    public int Pacs008Count { get; init; }
    public int HoldCount { get; init; }
    public int ExceptionCount { get; init; }
    public string? Approver { get; init; }
    public DateTime? ApprovedAtUtc { get; init; }
    public IReadOnlyList<string> ApprovalAuthorityRefs { get; init; } = Array.Empty<string>();
    public string? ProcessAckAuthorityRef { get; init; }
    public DateTime? ProcessAcknowledgedAtUtc { get; init; }
    public string? Mt199Reference { get; init; }
}
