namespace KoreCard.Module.Services;

/// <summary>
/// Sovereign card lifecycle — issuance, tokenisation, authorisation, limits, FX, 3DS, velocity controls.
/// </summary>
public interface IKoreCardSovereignService
{
    // ── Issuance ──────────────────────────────────────────────────────────────
    Task<IssueCardResultDto>    IssuePhysicalCardAsync(IssueCardRequestDto request, CancellationToken ct = default);
    Task<IssueCardResultDto>    IssueVirtualCardAsync(VirtualCardRequestDto request, CancellationToken ct = default);
    Task<CardInfoDto>           GetCardAsync(string cardId, string correlationId, CancellationToken ct = default);
    Task<CardActionResultDto>   ActivateCardAsync(string cardId, string activationCode, string correlationId, CancellationToken ct = default);
    Task<CardActionResultDto>   SuspendCardAsync(string cardId, string reason, string correlationId, CancellationToken ct = default);
    Task<CardActionResultDto>   ReinstateCardAsync(string cardId, string correlationId, CancellationToken ct = default);
    Task<CardActionResultDto>   CancelCardAsync(string cardId, string reason, string correlationId, CancellationToken ct = default);
    Task<CardActionResultDto>   ReplaceCardAsync(ReplaceCardRequestDto request, CancellationToken ct = default);

    // ── Tokenisation (PCI-DSS) ────────────────────────────────────────────────
    Task<TokeniseCardResultDto> TokeniseCardAsync(TokeniseCardRequestDto request, CancellationToken ct = default);
    Task<DetokeniseResultDto>   DetokeniseAsync(string token, string correlationId, CancellationToken ct = default);
    Task<CardActionResultDto>   RevokeTokenAsync(string token, string correlationId, CancellationToken ct = default);
    Task<IReadOnlyList<TokenInfoDto>> ListActiveTokensAsync(string cardId, string correlationId, CancellationToken ct = default);

    // ── Authorisation & 3DS ──────────────────────────────────────────────────
    Task<AuthorisationResultDto> AuthoriseTransactionAsync(AuthoriseRequestDto request, CancellationToken ct = default);
    Task<AuthorisationResultDto> ReverseAuthorisationAsync(string authCode, string correlationId, CancellationToken ct = default);
    Task<ThreeDsResultDto>      Initiate3DsAuthAsync(ThreeDsRequestDto request, CancellationToken ct = default);
    Task<ThreeDsResultDto>      Complete3DsAuthAsync(string sessionId, string otp, string correlationId, CancellationToken ct = default);

    // ── MCC Routing & FX ─────────────────────────────────────────────────────
    Task<MccRoutingResultDto>   ResolveMccRouteAsync(MccRoutingRequestDto request, CancellationToken ct = default);
    Task<FxConversionResultDto> ConvertCardFxAsync(CardFxRequestDto request, CancellationToken ct = default);
    Task<decimal>               GetCardFxRateAsync(string fromCurrency, string toCurrency, string correlationId, CancellationToken ct = default);

    // ── Limits & Velocity ────────────────────────────────────────────────────
    Task<CardLimitsDto>         GetLimitsAsync(string cardId, string correlationId, CancellationToken ct = default);
    Task<CardActionResultDto>   UpdateLimitsAsync(UpdateLimitsRequestDto request, CancellationToken ct = default);
    Task<VelocityCheckResultDto> CheckVelocityAsync(VelocityCheckRequestDto request, CancellationToken ct = default);
    Task<IReadOnlyList<CardTransactionDto>> GetTransactionHistoryAsync(string cardId, DateTimeOffset from, DateTimeOffset to, string correlationId, CancellationToken ct = default);
    Task<CardSummaryDto>        GetCardSummaryAsync(string cardId, string correlationId, CancellationToken ct = default);
}

// ── DTOs ─────────────────────────────────────────────────────────────────────

public record IssueCardRequestDto(
    string AccountId, string HolderName, string HolderIdNumber,
    string CardNetwork, string ProductCode, string Currency,
    decimal CreditLimit, string DeliveryAddress, string CorrelationId);

public record VirtualCardRequestDto(
    string AccountId, string HolderName, string CardNetwork,
    string Currency, decimal SpendLimit, DateTimeOffset ExpiresAt,
    string CorrelationId);

public record IssueCardResultDto(
    bool Success, string CardId, string MaskedPan, string ExpiryMmYy,
    string Status, DateTime IssuedAt, string? ErrorMessage);

public record ReplaceCardRequestDto(
    string CardId, string Reason, string DeliveryAddress, string CorrelationId);

public record TokeniseCardRequestDto(
    string CardId, string DeviceId, string DeviceType,
    string WalletProvider, string CorrelationId);

public record TokeniseCardResultDto(
    bool Success, string Token, string TokenSuffix,
    string TokenStatus, DateTime IssuedAt, string? ErrorMessage);

public record DetokeniseResultDto(
    bool Success, string MaskedPan, string CardId,
    string Network, string? ErrorMessage);

public record TokenInfoDto(
    string Token, string TokenSuffix, string DeviceType,
    string WalletProvider, string Status, DateTime IssuedAt);

public record AuthoriseRequestDto(
    string CardToken, decimal Amount, string Currency,
    string MerchantId, string MerchantName, int Mcc,
    string PosEntryMode, string CorrelationId);

public record AuthorisationResultDto(
    bool Approved, string AuthCode, string DeclineReason,
    decimal ApprovedAmount, string Currency, DateTime ProcessedAt, string CorrelationId);

public record ThreeDsRequestDto(
    string CardToken, decimal Amount, string Currency,
    string MerchantId, string ReturnUrl, string CorrelationId);

public record ThreeDsResultDto(
    bool Success, string SessionId, string Status,
    string? RedirectUrl, string? Eci, string? Cavv, string? ErrorMessage);

public record MccRoutingRequestDto(
    int Mcc, string CardNetwork, string IssuingCountry,
    string AcquiringCountry, decimal Amount, string CorrelationId);

public record MccRoutingResultDto(
    bool Success, string RouteId, string ProcessorId,
    string InterchangeCategory, decimal InterchangeFeeRate, string? ErrorMessage);

public record CardFxRequestDto(
    string CardId, decimal Amount, string FromCurrency,
    string ToCurrency, string CorrelationId);

public record FxConversionResultDto(
    bool Success, decimal ConvertedAmount, decimal Rate,
    decimal FxFee, string RateTimestamp, string? ErrorMessage);

public record CardLimitsDto(
    string CardId, decimal DailySpendLimit, decimal MonthlySpendLimit,
    decimal SingleTxLimit, decimal DailyAtmLimit, decimal CurrentDailySpend,
    decimal CurrentMonthlySpend);

public record UpdateLimitsRequestDto(
    string CardId, decimal? DailySpendLimit, decimal? MonthlySpendLimit,
    decimal? SingleTxLimit, decimal? DailyAtmLimit, string CorrelationId);

public record VelocityCheckRequestDto(
    string CardId, decimal Amount, string Currency,
    string TransactionType, string CorrelationId);

public record VelocityCheckResultDto(
    bool Allowed, string? BlockReason, decimal RemainingDailyLimit,
    decimal RemainingMonthlyLimit);

public record CardTransactionDto(
    string TransactionId, DateTimeOffset Timestamp, decimal Amount,
    string Currency, string MerchantName, int Mcc, string Status);

public record CardSummaryDto(
    string CardId, string MaskedPan, string Network, string Status,
    string Currency, decimal AvailableBalance, int ActiveTokenCount,
    DateTime IssuedAt, DateTime ExpiresAt);

public record CardActionResultDto(
    bool Success, string CardId, string NewStatus,
    DateTime ProcessedAt, string? ErrorMessage);

public record CardInfoDto(
    string CardId, string MaskedPan, string ExpiryMmYy,
    string Network, string Status, string AccountId,
    string HolderName, string Currency, DateTime IssuedAt,
    DateTime ExpiresAt, string? ErrorMessage);
