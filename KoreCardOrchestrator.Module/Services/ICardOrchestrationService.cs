namespace KoreCardOrchestrator.Module.Services;

public interface ICardOrchestrationService
{
    Task<CardIssuanceResult> IssueCardAsync(CardIssuanceRequest request);
    Task<CardActivationResult> ActivateCardAsync(string cardId, CardActivationRequest request);
    Task<bool> DeactivateCardAsync(string cardId, string reason);
    Task<CardDetails> GetCardDetailsAsync(string cardId);
    Task<IEnumerable<CardSummary>> GetUserCardsAsync(string userId);
    Task<CardTransactionResult> ProcessTransactionAsync(CardTransactionRequest request);
    Task<bool> SetCardLimitsAsync(string cardId, CardLimits limits);
    Task<CardLimits> GetCardLimitsAsync(string cardId);
    Task<bool> BlockCardAsync(string cardId, string reason);
    Task<bool> UnblockCardAsync(string cardId);
    Task<CardReplacementResult> RequestReplacementAsync(string cardId, CardReplacementRequest request);
    Task<PinChangeResult> ChangePinAsync(string cardId, PinChangeRequest request);
    Task<IEnumerable<CardTransaction>> GetTransactionHistoryAsync(string cardId, DateTime from, DateTime to);
    Task<CardBalanceInfo> GetCardBalanceAsync(string cardId);
    Task<bool> TopUpCardAsync(string cardId, TopUpRequest request);
}

public record CardIssuanceRequest(
    string UserId, string CardType, string Currency,
    string DeliveryAddress, string? NameOnCard,
    Dictionary<string, string>? Metadata);

public record CardIssuanceResult(
    string CardId, string MaskedPan, string CardType,
    string Status, DateTime IssuedAt, DateTime ExpiresAt,
    string? TrackingNumber);

public record CardActivationRequest(
    string ActivationCode, string? Pin);

public record CardActivationResult(
    string CardId, string Status, DateTime ActivatedAt);

public record CardDetails(
    string CardId, string UserId, string MaskedPan,
    string CardType, string Status, string Currency,
    DateTime IssuedAt, DateTime ExpiresAt,
    CardLimits Limits, Dictionary<string, string> Metadata);

public record CardSummary(
    string CardId, string MaskedPan, string CardType,
    string Status, string Currency, decimal Balance);

public record CardTransactionRequest(
    string CardId, string MerchantId, string MerchantName,
    decimal Amount, string Currency, string TransactionType,
    string? Description);

public record CardTransactionResult(
    string TransactionId, string CardId, string Status,
    decimal Amount, string Currency, DateTime ProcessedAt,
    string? AuthorizationCode, string? DeclineReason);

public record CardLimits(
    decimal DailyLimit, decimal MonthlyLimit,
    decimal SingleTransactionLimit, int DailyTransactionCount,
    bool AtmWithdrawalEnabled, bool OnlineTransactionsEnabled,
    bool InternationalTransactionsEnabled);

public record CardReplacementRequest(
    string Reason, string DeliveryAddress, bool ExpressDelivery);

public record CardReplacementResult(
    string NewCardId, string OldCardId, string Status,
    DateTime RequestedAt, string? TrackingNumber);

public record PinChangeRequest(
    string CurrentPin, string NewPin);

public record PinChangeResult(
    string CardId, bool Success, DateTime ChangedAt);

public record CardTransaction(
    string TransactionId, DateTime Timestamp, string Type,
    decimal Amount, string Currency, string MerchantName,
    string Status, string? AuthorizationCode);

public record CardBalanceInfo(
    string CardId, decimal AvailableBalance, decimal PendingBalance,
    decimal TotalBalance, string Currency, DateTime LastUpdated);

public record TopUpRequest(
    decimal Amount, string SourceType, string SourceId);
