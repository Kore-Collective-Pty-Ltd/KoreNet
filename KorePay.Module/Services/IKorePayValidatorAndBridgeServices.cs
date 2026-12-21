namespace KorePay.Module.Services;

/// <summary>
/// KorePay payment validation — pre-flight validator for all payment rails.
/// Enforces AML, velocity limits, sanctions, FX rules, and fraud gates.
/// Fail explicitly on any violation — never auto-correct or pass through.
/// </summary>
public interface IKorePaymentValidatorService
{
    // Pre-flight Validation
    Task<PaymentValidationResultDto> ValidatePaymentAsync(ValidatePaymentRequestDto request, CancellationToken cancellationToken = default);
    Task<PaymentValidationResultDto> ValidateIntraPaymentAsync(ValidateIntraPaymentRequestDto request, CancellationToken cancellationToken = default);
    Task<PaymentValidationResultDto> ValidateCrossBorderPaymentAsync(ValidateCrossBorderRequestDto request, CancellationToken cancellationToken = default);
    Task<PaymentValidationResultDto> ValidateRtgsPaymentAsync(ValidateRtgsRequestDto request, CancellationToken cancellationToken = default);

    // AML / CFT
    Task<AmlScreenResultDto> ScreenAmlAsync(string koreId, decimal amount, string currency, string destinationCountry, string transactionType, CancellationToken cancellationToken = default);
    Task<SanctionsResultDto> CheckSanctionsAsync(string fromKoreId, string toKoreId, string[] additionalParties, CancellationToken cancellationToken = default);
    Task<PepResultDto> CheckPepStatusAsync(string koreId, CancellationToken cancellationToken = default);

    // Velocity & Limits
    Task<VelocityCheckResultDto> CheckVelocityLimitsAsync(string koreId, decimal amount, string currency, string rail, string period, CancellationToken cancellationToken = default);
    Task<LimitCheckResultDto> CheckPaymentLimitsAsync(string koreId, decimal amount, string currency, string paymentType, CancellationToken cancellationToken = default);

    // FX Validation
    Task<FxValidationResultDto> ValidateFxConversionAsync(decimal fromAmount, string fromCurrency, string toCurrency, decimal proposedRate, string rateSource, CancellationToken cancellationToken = default);
    Task<FxSpreadResultDto> GetFxSpreadAsync(string currencyPair, string corridor, CancellationToken cancellationToken = default);

    // Fraud
    Task<FraudCheckResultDto> CheckFraudRiskAsync(FraudCheckRequestDto request, CancellationToken cancellationToken = default);
    Task<DeviceFingerprintResultDto> ValidateDeviceFingerprintAsync(string koreId, string deviceFingerprint, string ipAddress, CancellationToken cancellationToken = default);
}

/// <summary>
/// LICK settlement bridge — routes settled obligations to the correct
/// ledger corridor and ensures atomic finality.
/// </summary>
public interface ILickSettlementBridgeService
{
    Task<LickSettleResultDto> SettleObligationAsync(LickSettleRequestDto request, CancellationToken cancellationToken = default);
    Task<LickSettleResultDto> SettleBatchAsync(LickBatchSettleRequestDto request, CancellationToken cancellationToken = default);
    Task<LickSettleResultDto> ReverseSettlementAsync(string settlementId, string reason, string[] authorizedSigners, CancellationToken cancellationToken = default);
    Task<SettlementCorridorDto> GetCorridorConfigAsync(string fromCurrency, string toCurrency, string fromJurisdiction, string toJurisdiction, CancellationToken cancellationToken = default);
    Task<LickPositionDto> GetNetPositionAsync(string entityId, string currency, DateTime settlementDate, CancellationToken cancellationToken = default);
    Task<LickFinalityDto> ConfirmFinalityAsync(string settlementId, string lickSignature, CancellationToken cancellationToken = default);
}

/// <summary>
/// Sovereign LICK validator — validates LICK payloads, signatures, and
/// cross-chain attestation before any settlement is permitted to proceed.
/// </summary>
public interface ILickSovereignValidatorService
{
    Task<LickValidationResultDto> ValidateLickSignatureAsync(string payload, string signature, string signerKoreId, CancellationToken cancellationToken = default);
    Task<LickValidationResultDto> ValidateLickPayloadAsync(string payload, string schemaVersion, CancellationToken cancellationToken = default);
    Task<LickValidationResultDto> ValidateCrossChainAttestationAsync(string lickId, string chainId, string txHash, CancellationToken cancellationToken = default);
    Task<LickValidationResultDto> ValidateMultiSigQuorumAsync(string lickId, string[] signatures, int requiredQuorum, CancellationToken cancellationToken = default);
}

// ── DTOs ──────────────────────────────────────────────────────────────────────

public record ValidatePaymentRequestDto(string CorrelationId, string FromKoreId, string ToKoreId, decimal Amount, string Currency, string PaymentType, string Rail, Dictionary<string, string> Metadata);
public record ValidateIntraPaymentRequestDto(string CorrelationId, string FromKoreId, string ToKoreId, decimal Amount, string Currency, string Reference);
public record ValidateCrossBorderRequestDto(string CorrelationId, string FromKoreId, string ToKoreId, decimal Amount, string FromCurrency, string ToCurrency, string FromCountry, string ToCountry, string Purpose, string Rail);
public record ValidateRtgsRequestDto(string CorrelationId, string FromKoreId, string ToKoreId, decimal Amount, string Currency, string SettlementAccount, string Uetr);
public record FraudCheckRequestDto(string KoreId, string DeviceId, string IpAddress, decimal Amount, string Currency, string TransactionType, string MerchantCategory, Dictionary<string, object> SessionData);

public record PaymentValidationResultDto(bool IsValid, string ValidationId, string Status, string[] PassedChecks, string[] FailedChecks, string? BlockReason, string CorrelationId, DateTime ValidatedAt);
public record AmlScreenResultDto(bool IsClean, string ScreeningId, string KoreId, string[] TriggeredRules, string RiskRating, DateTime ScreenedAt);
public record SanctionsResultDto(bool IsClear, string ScreeningId, bool SenderSanctioned, bool ReceiverSanctioned, string[] MatchedListIds, DateTime ScreenedAt);
public record PepResultDto(bool IsPep, string KoreId, string PepCategory, string[] MatchedLists, DateTime ScreenedAt);
public record VelocityCheckResultDto(bool WithinLimits, string KoreId, string Rail, decimal PeriodUsed, decimal PeriodLimit, string Currency, string Period, DateTime CheckedAt);
public record LimitCheckResultDto(bool WithinLimits, string KoreId, string PaymentType, decimal TransactionLimit, decimal DailyRemaining, decimal MonthlyRemaining, string Currency);
public record FxValidationResultDto(bool IsValid, string CurrencyPair, decimal ProposedRate, decimal MidRate, decimal MaxAllowedDeviation, string? ViolationReason, DateTime ValidatedAt);
public record FxSpreadResultDto(string CurrencyPair, string Corridor, decimal BidRate, decimal AskRate, decimal Spread, string Authority, DateTime EffectiveAt);
public record FraudCheckResultDto(bool IsHighRisk, string CheckId, int RiskScore, string RiskBand, string[] TriggeredSignals, string RecommendedAction, DateTime CheckedAt);
public record DeviceFingerprintResultDto(bool IsKnownDevice, string DeviceId, string KoreId, string TrustLevel, bool IsVpn, bool IsTor, DateTime VerifiedAt);

public record LickSettleRequestDto(string LickId, string CorrelationId, string FromKoreId, string ToKoreId, decimal Amount, string Currency, string Corridor, string LickSignature, DateTime SettlementDate);
public record LickBatchSettleRequestDto(string BatchId, LickSettleRequestDto[] Obligations, string CorrelationId, DateTime SettlementDate);
public record LickSettleResultDto(bool Success, string SettlementId, string Status, decimal SettledAmount, string Currency, string LickSignature, DateTime SettledAt);
public record SettlementCorridorDto(string FromCurrency, string ToCurrency, string Rail, decimal FxRate, string ClearingAgent, string CorrespondentBic, int SettlementCutoffUtcHour);
public record LickPositionDto(string EntityId, string Currency, decimal GrossDebit, decimal GrossCredit, decimal NetPosition, DateTime AsOf);
public record LickFinalityDto(bool IsFinal, string SettlementId, string Status, string LickSignature, DateTime FinalityAt);
public record LickValidationResultDto(bool IsValid, string ValidationId, string? FailureReason, string[] PassedChecks, DateTime ValidatedAt);
