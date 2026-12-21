namespace KoreSettlement.Module.Services;

// ─────────────────────────────────────────────────────────────────────────────
// KoreSettlement — Sovereign multi-rail settlement state machine
// Handles net settlement windows, intra-day clearing, RTGS, SWIFT ISO 20022,
// position management, finality confirmation, and exception handling.
// ─────────────────────────────────────────────────────────────────────────────

public interface IKoreSettlementEngineService
{
    // ── Settlement Windows ────────────────────────────────────────────────────
    Task<SettlementWindowResultDto> OpenSettlementWindowAsync(OpenWindowRequestDto request, CancellationToken ct = default);
    Task<SettlementWindowResultDto> CloseSettlementWindowAsync(string windowId, string lickSignature, CancellationToken ct = default);
    Task<SettlementWindowInfoDto?> GetWindowAsync(string windowId, CancellationToken ct = default);
    Task<IEnumerable<SettlementWindowInfoDto>> GetActiveWindowsAsync(CancellationToken ct = default);

    // ── Net Settlement ────────────────────────────────────────────────────────
    Task<NetSettlementResultDto> RunNetSettlementAsync(RunNetSettlementRequestDto request, CancellationToken ct = default);
    Task<NetPositionDto> CalculateNetPositionsAsync(string windowId, CancellationToken ct = default);
    Task<IEnumerable<SettlementInstructionDto>> GenerateSettlementInstructionsAsync(string windowId, CancellationToken ct = default);
    Task<NetSettlementResultDto> ExecuteSettlementInstructionsAsync(string windowId, string lickSignature, CancellationToken ct = default);

    // ── Intra-Day Settlement ──────────────────────────────────────────────────
    Task<SettlementResultDto> RunIntraDaySettlementAsync(IntraDaySettlementRequestDto request, CancellationToken ct = default);
    Task<SettlementResultDto> RunRealTimeGrossSettlementAsync(RtgsSettlementRequestDto request, CancellationToken ct = default);

    // ── Position Management ───────────────────────────────────────────────────
    Task<PositionDto> GetPositionAsync(string participantId, string currency, CancellationToken ct = default);
    Task<IEnumerable<PositionDto>> GetAllPositionsAsync(string currency, CancellationToken ct = default);
    Task<FundingResultDto> FundSettlementAccountAsync(FundingRequestDto request, CancellationToken ct = default);
    Task<bool> CheckSettlementCreditAsync(string participantId, decimal amount, string currency, CancellationToken ct = default);

    // ── Finality ──────────────────────────────────────────────────────────────
    Task<FinalityConfirmationDto> ConfirmFinalityAsync(string settlementId, string lickSignature, CancellationToken ct = default);
    Task<FinalityStatusDto> GetFinalityStatusAsync(string settlementId, CancellationToken ct = default);
    Task<ReconciliationResultDto> ReconcileSettlementAsync(string windowId, CancellationToken ct = default);

    // ── Exceptions ────────────────────────────────────────────────────────────
    Task<IEnumerable<SettlementExceptionDto>> GetExceptionsAsync(string windowId, CancellationToken ct = default);
    Task<SettlementResultDto> ResolveExceptionAsync(string exceptionId, string resolution, string lickSignature, CancellationToken ct = default);
    Task<SettlementResultDto> EscalateExceptionAsync(string exceptionId, string reason, CancellationToken ct = default);

    // ── Reporting ─────────────────────────────────────────────────────────────
    Task<SettlementReportDto> GenerateSarb5ReportAsync(DateTime date, CancellationToken ct = default);
    Task<SettlementSummaryDto> GetSettlementSummaryAsync(DateTime date, CancellationToken ct = default);
}

// ── Request DTOs ──────────────────────────────────────────────────────────────
public record OpenWindowRequestDto(
    string WindowType,
    DateTime WindowStart,
    DateTime WindowEnd,
    string Currency,
    IEnumerable<string> ParticipantIds,
    string LickSignature,
    string CorrelationId);

public record RunNetSettlementRequestDto(
    string WindowId,
    string LickSignature,
    string CorrelationId,
    bool DryRun = false);

public record IntraDaySettlementRequestDto(
    IEnumerable<string> ObligationIds,
    string LickSignature,
    string CorrelationId,
    string? Corridor = null);

public record RtgsSettlementRequestDto(
    string SourceBic,
    string DestinationBic,
    decimal Amount,
    string Currency,
    string SwiftMsgRef,
    string LickSignature,
    string CorrelationId);

public record FundingRequestDto(
    string ParticipantId,
    decimal Amount,
    string Currency,
    string SourceAccount,
    string LickSignature,
    string CorrelationId);

// ── Result/Info DTOs ──────────────────────────────────────────────────────────
public record SettlementResultDto(
    bool Success,
    string SettlementId,
    string Status,
    decimal Amount,
    string Currency,
    DateTime Timestamp,
    string? ErrorCode,
    string? ErrorMessage);

public record SettlementWindowResultDto(
    bool Success,
    string WindowId,
    string Status,
    DateTime WindowStart,
    DateTime WindowEnd,
    string? ErrorMessage);

public record SettlementWindowInfoDto(
    string WindowId,
    string WindowType,
    string Status,
    DateTime WindowStart,
    DateTime WindowEnd,
    string Currency,
    int ParticipantCount,
    int ObligationCount,
    decimal TotalGrossValue,
    decimal TotalNetValue,
    DateTime? ClosedAt);

public record NetSettlementResultDto(
    bool Success,
    string WindowId,
    int InstructionsGenerated,
    int InstructionsExecuted,
    int InstructionsFailed,
    decimal TotalSettled,
    decimal TotalFailed,
    string Currency,
    IEnumerable<string> FailedParticipants,
    DateTime Timestamp);

public record NetPositionDto(
    string WindowId,
    IEnumerable<ParticipantPositionDto> Positions,
    decimal TotalLong,
    decimal TotalShort,
    decimal NetPosition,
    string Currency,
    DateTime CalculatedAt);

public record ParticipantPositionDto(
    string ParticipantId,
    decimal GrossCredits,
    decimal GrossDebits,
    decimal NetPosition,
    bool IsNetLong,
    bool HasSufficientFunds);

public record SettlementInstructionDto(
    string InstructionId,
    string FromParticipantId,
    string ToParticipantId,
    decimal Amount,
    string Currency,
    string Status,
    string? TxRef,
    DateTime GeneratedAt);

public record PositionDto(
    string ParticipantId,
    string Currency,
    decimal Balance,
    decimal AvailableCredit,
    decimal PendingDebits,
    decimal PendingCredits,
    DateTime AsOf);

public record FundingResultDto(
    bool Success,
    string FundingId,
    string ParticipantId,
    decimal Amount,
    string Currency,
    string Status,
    DateTime Timestamp,
    string? ErrorMessage);

public record FinalityConfirmationDto(
    bool Confirmed,
    string SettlementId,
    string LickHash,
    string UllEntryId,
    DateTime FinalizedAt,
    string? ErrorMessage);

public record FinalityStatusDto(
    string SettlementId,
    bool IsFinalized,
    int ConfirmationCount,
    int RequiredConfirmations,
    DateTime? FinalizedAt);

public record ReconciliationResultDto(
    string WindowId,
    bool IsReconciled,
    int MatchedCount,
    int UnmatchedCount,
    decimal MatchedValue,
    decimal UnmatchedValue,
    IEnumerable<string> UnmatchedIds,
    DateTime ReconciledAt);

public record SettlementExceptionDto(
    string ExceptionId,
    string SettlementId,
    string ExceptionType,
    string Description,
    string Severity,
    string Status,
    DateTime RaisedAt,
    string? AssignedTo);

public record SettlementReportDto(
    DateTime Date,
    string ReportType,
    string ReportRef,
    int TotalTransactions,
    decimal TotalValue,
    string Currency,
    IEnumerable<object> LineItems,
    DateTime GeneratedAt);

public record SettlementSummaryDto(
    DateTime Date,
    int WindowsProcessed,
    int ObligationsSettled,
    int ObligationsFailed,
    decimal TotalSettledValue,
    decimal TotalFailedValue,
    string Currency,
    decimal SettlementRate);
