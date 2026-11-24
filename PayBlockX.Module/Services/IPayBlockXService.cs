namespace PayBlockX.Module.Services;

// ─────────────────────────────────────────────────────────────────────────────
// PayBlockX — Sovereign blockchain-settled payment execution service
// Handles on-chain payment initiation, atomic settlement, cross-chain routing,
// escrow release, and LICK-gated payment finality.
// ─────────────────────────────────────────────────────────────────────────────

public interface IPayBlockXService
{
    // ── Payment Initiation ────────────────────────────────────────────────────
    /// <summary>
    /// TRUTH-ADOPT: implementations MUST pass this call through
    /// <see cref="PayBlockXTruthGuards.GateAsync"/> (internal-outcome decision +
    /// payment-identity dedupe) before any chain submission and fail closed on
    /// denial; rail acceptance is TransportAck evidence only.
    /// </summary>
    Task<PayBlockXResultDto> InitiatePaymentAsync(PayBlockXPaymentRequestDto request, CancellationToken ct = default);
    Task<PayBlockXResultDto> InitiateCrossChainPaymentAsync(CrossChainPaymentRequestDto request, CancellationToken ct = default);
    Task<PayBlockXResultDto> InitiateAtomicPaymentAsync(AtomicPaymentRequestDto request, CancellationToken ct = default);
    Task<PayBlockXResultDto> InitiateBatchPaymentAsync(BatchPaymentRequestDto request, CancellationToken ct = default);

    // ── Escrow Management ─────────────────────────────────────────────────────
    Task<EscrowResultDto> LockInEscrowAsync(EscrowLockRequestDto request, CancellationToken ct = default);
    Task<EscrowResultDto> ReleaseEscrowAsync(string escrowId, string lickSignature, CancellationToken ct = default);
    Task<EscrowResultDto> RefundEscrowAsync(string escrowId, string lickSignature, string reason, CancellationToken ct = default);
    Task<EscrowInfoDto?> GetEscrowAsync(string escrowId, CancellationToken ct = default);
    Task<IEnumerable<EscrowInfoDto>> GetActiveEscrowsAsync(CancellationToken ct = default);

    // ── Settlement ────────────────────────────────────────────────────────────
    /// <summary>
    /// TRUTH-ADOPT: implementations MUST pass this call through
    /// <see cref="PayBlockXTruthGuards.GateAsync"/> with scope
    /// "PayBlockX.Settlement" and fail closed on denial; a settle/finality
    /// claim requires authenticated settlement evidence — chain acceptance
    /// alone is TransportAck only.
    /// </summary>
    Task<PayBlockXResultDto> SettlePaymentAsync(string paymentId, string lickSignature, CancellationToken ct = default);
    Task<PayBlockXResultDto> ConfirmFinalityAsync(string paymentId, string txHash, CancellationToken ct = default);
    Task<PayBlockXResultDto> ReversePaymentAsync(string paymentId, string lickSignature, string reason, CancellationToken ct = default);

    // ── Query ─────────────────────────────────────────────────────────────────
    Task<PayBlockXPaymentStatusDto?> GetPaymentStatusAsync(string paymentId, CancellationToken ct = default);
    Task<IEnumerable<PayBlockXPaymentStatusDto>> GetPaymentsByCorrelationAsync(string correlationId, CancellationToken ct = default);
    Task<BlockchainTxInfoDto?> GetTransactionOnChainAsync(string txHash, string chain, CancellationToken ct = default);
    Task<PayBlockXSummaryDto> GetDailySummaryAsync(DateTime date, CancellationToken ct = default);

    // ── Compliance ────────────────────────────────────────────────────────────
    Task<AmlScreeningResultDto> ScreenPaymentAmlAsync(string paymentId, CancellationToken ct = default);
    Task<SanctionsCheckResultDto> CheckPaymentSanctionsAsync(string paymentId, CancellationToken ct = default);
    Task<bool> ValidateLickSignatureAsync(string paymentId, string lickSignature, CancellationToken ct = default);
}

// ── Request DTOs ──────────────────────────────────────────────────────────────
public record PayBlockXPaymentRequestDto(
    string SourceAddress,
    string DestinationAddress,
    decimal Amount,
    string Currency,
    string Chain,
    string LickSignature,
    string CorrelationId,
    string? Reference = null,
    Dictionary<string, string>? Metadata = null);

public record CrossChainPaymentRequestDto(
    string SourceChain,
    string DestinationChain,
    string SourceAddress,
    string DestinationAddress,
    decimal SourceAmount,
    string SourceCurrency,
    decimal DestinationAmount,
    string DestinationCurrency,
    string LickSignature,
    string CorrelationId,
    int TimelockMinutes = 60);

public record AtomicPaymentRequestDto(
    string SourceChain,
    string DestinationChain,
    string InitiatorAddress,
    string ParticipantAddress,
    decimal Amount,
    string Currency,
    string LickSignature,
    string CorrelationId,
    int TimelockHours = 24);

public record BatchPaymentRequestDto(
    IEnumerable<PayBlockXPaymentRequestDto> Payments,
    string BatchLickSignature,
    string CorrelationId,
    bool AtomicAll = false);

public record EscrowLockRequestDto(
    string PayerAddress,
    string BeneficiaryAddress,
    decimal Amount,
    string Currency,
    string Chain,
    string LickSignature,
    string CorrelationId,
    DateTime? ReleaseAfter = null,
    string? Condition = null);

// ── Result DTOs ───────────────────────────────────────────────────────────────
public record PayBlockXResultDto(
    bool Success,
    string PaymentId,
    string Status,
    string? TxHash,
    string? BlockHash,
    string? RunId,
    decimal? FeeEstimate,
    DateTime Timestamp,
    string? ErrorCode,
    string? ErrorMessage);

public record EscrowResultDto(
    bool Success,
    string EscrowId,
    string Status,
    string? TxHash,
    decimal Amount,
    string Currency,
    DateTime Timestamp,
    string? ErrorMessage);

public record EscrowInfoDto(
    string EscrowId,
    string PayerAddress,
    string BeneficiaryAddress,
    decimal Amount,
    string Currency,
    string Chain,
    string Status,
    DateTime CreatedAt,
    DateTime? ReleasedAt,
    string CorrelationId);

public record PayBlockXPaymentStatusDto(
    string PaymentId,
    string Status,
    string Chain,
    string SourceAddress,
    string DestinationAddress,
    decimal Amount,
    string Currency,
    string? TxHash,
    int Confirmations,
    bool IsFinalized,
    DateTime CreatedAt,
    DateTime? FinalizedAt,
    string CorrelationId);

public record BlockchainTxInfoDto(
    string TxHash,
    string Chain,
    string From,
    string To,
    decimal Value,
    int Confirmations,
    bool IsFinalized,
    DateTime BlockTimestamp,
    long BlockNumber);

public record PayBlockXSummaryDto(
    DateTime Date,
    int TotalPayments,
    int SuccessfulPayments,
    int FailedPayments,
    int PendingPayments,
    decimal TotalVolume,
    string Currency,
    decimal TotalFees);

public record AmlScreeningResultDto(
    string PaymentId,
    bool Passed,
    string RiskLevel,
    IEnumerable<string> Flags,
    string ScreeningReference,
    DateTime ScreenedAt);

public record SanctionsCheckResultDto(
    string PaymentId,
    bool Clear,
    IEnumerable<string> Matches,
    string CheckReference,
    DateTime CheckedAt);
