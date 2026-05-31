namespace KoreCardGateway.Module.Services;

/// <summary>
/// Card gateway orchestration — smart routing, failover, multi-rail processing,
/// settlement batching, chargeback lifecycle, gateway health.
/// </summary>
public interface ICardGatewayOrchestrationService
{
    // ── Routing & Authorisation ───────────────────────────────────────────────
    Task<GatewayAuthResultDto>    RouteAuthorisationAsync(GatewayAuthRequestDto request, CancellationToken ct = default);
    Task<GatewayAuthResultDto>    RetryAuthorisationAsync(string originalAuthId, string correlationId, CancellationToken ct = default);
    Task<GatewayActionResultDto>  ReverseAuthorisationAsync(string authId, string correlationId, CancellationToken ct = default);
    Task<GatewayRoutingPlanDto>   PlanRouteAsync(RoutingPlanRequestDto request, CancellationToken ct = default);

    // ── Capture & Settlement ─────────────────────────────────────────────────
    Task<CaptureResultDto>        CaptureAsync(CaptureRequestDto request, CancellationToken ct = default);
    Task<CaptureResultDto>        PartialCaptureAsync(string authId, decimal amount, string correlationId, CancellationToken ct = default);
    Task<SettlementBatchResultDto> SubmitSettlementBatchAsync(SettlementBatchRequestDto request, CancellationToken ct = default);
    Task<SettlementBatchResultDto> GetBatchStatusAsync(string batchId, string correlationId, CancellationToken ct = default);
    Task<IReadOnlyList<SettlementBatchResultDto>> ListPendingBatchesAsync(string gatewayId, string correlationId, CancellationToken ct = default);

    // ── Refunds ───────────────────────────────────────────────────────────────
    Task<RefundResultDto>         ProcessRefundAsync(RefundRequestDto request, CancellationToken ct = default);
    Task<RefundResultDto>         GetRefundStatusAsync(string refundId, string correlationId, CancellationToken ct = default);

    // ── Chargebacks ───────────────────────────────────────────────────────────
    Task<ChargebackResultDto>     RaiseChargebackAsync(ChargebackRequestDto request, CancellationToken ct = default);
    Task<ChargebackResultDto>     SubmitChargebackEvidenceAsync(ChargebackEvidenceDto evidence, CancellationToken ct = default);
    Task<ChargebackResultDto>     GetChargebackStatusAsync(string chargebackId, string correlationId, CancellationToken ct = default);
    Task<ChargebackResultDto>     AcceptChargebackAsync(string chargebackId, string correlationId, CancellationToken ct = default);

    // ── Gateway Health & Failover ─────────────────────────────────────────────
    Task<IReadOnlyList<GatewayStatusDto>> GetAllGatewayStatusAsync(string correlationId, CancellationToken ct = default);
    Task<GatewayStatusDto>        GetGatewayStatusAsync(string gatewayId, string correlationId, CancellationToken ct = default);
    Task<GatewayActionResultDto>  FailoverGatewayAsync(string fromGatewayId, string toGatewayId, string correlationId, CancellationToken ct = default);
    Task<GatewayActionResultDto>  ReinstateGatewayAsync(string gatewayId, string correlationId, CancellationToken ct = default);
    Task<GatewayMetricsDto>       GetGatewayMetricsAsync(string gatewayId, DateTimeOffset from, DateTimeOffset to, string correlationId, CancellationToken ct = default);
}

// ── DTOs ─────────────────────────────────────────────────────────────────────

public record GatewayAuthRequestDto(
    string CardToken, decimal Amount, string Currency,
    string MerchantId, string MerchantCountry, int Mcc,
    string PosEntryMode, bool PreferLowCost, string CorrelationId);

public record GatewayAuthResultDto(
    bool Approved, string AuthId, string GatewayId, string GatewayAuthCode,
    string DeclineCode, string DeclineReason, decimal ApprovedAmount,
    string Currency, int LatencyMs, DateTime ProcessedAt, string CorrelationId);

public record RoutingPlanRequestDto(
    string CardNetwork, string IssuingCountry, string AcquiringCountry,
    decimal Amount, string Currency, int Mcc, bool IsHighValue, string CorrelationId);

public record GatewayRoutingPlanDto(
    string PrimaryGatewayId, string FallbackGatewayId,
    string RoutingReason, decimal EstimatedFee, string CorrelationId);

public record CaptureRequestDto(
    string AuthId, decimal Amount, string CorrelationId);

public record CaptureResultDto(
    bool Success, string CaptureId, string GatewayId,
    decimal CapturedAmount, DateTime CapturedAt, string? ErrorMessage);

public record SettlementBatchRequestDto(
    string GatewayId, DateTimeOffset SettlementDate,
    IReadOnlyList<string> CaptureIds, string CorrelationId);

public record SettlementBatchResultDto(
    bool Success, string BatchId, string GatewayId,
    string Status, int TransactionCount, decimal TotalAmount,
    string Currency, DateTime SubmittedAt, string? ErrorMessage);

public record RefundRequestDto(
    string CaptureId, decimal Amount, string Reason, string CorrelationId);

public record RefundResultDto(
    bool Success, string RefundId, string GatewayId,
    decimal RefundedAmount, string Status, DateTime ProcessedAt, string? ErrorMessage);

public record ChargebackRequestDto(
    string TransactionId, decimal Amount, string Currency,
    string ReasonCode, string Description, string CorrelationId);

public record ChargebackEvidenceDto(
    string ChargebackId, string EvidenceType,
    string EvidenceUrl, string Description, string CorrelationId);

public record ChargebackResultDto(
    bool Success, string ChargebackId, string Status,
    string Stage, DateTime UpdatedAt, string? ErrorMessage);

public record GatewayStatusDto(
    string GatewayId, string Name, string Status,
    decimal UptimePct, int AvgLatencyMs, DateTime LastChecked);

public record GatewayActionResultDto(
    bool Success, string GatewayId, string NewStatus,
    DateTime ProcessedAt, string? ErrorMessage);

public record GatewayMetricsDto(
    string GatewayId, decimal ApprovalRate, decimal DeclineRate,
    int TotalTransactions, int TotalFailovers, decimal AvgLatencyMs,
    decimal TotalVolume, string Currency);
