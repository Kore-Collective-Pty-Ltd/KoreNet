namespace OnOffRamp.Module.Services;

public interface IOnOffRampService
{
    // Health
    Task<HealthCheckResult> GetHealthAsync();
    
    // On-Ramp (Fiat to Crypto)
    Task<OnRampQuote> GetOnRampQuoteAsync(OnRampQuoteRequest request);
    Task<OnRampResult> ExecuteOnRampAsync(OnRampRequest request);
    Task<OnRampStatus> GetOnRampStatusAsync(string orderId);
    Task<IEnumerable<OnRampOrder>> GetOnRampHistoryAsync(string userId, int limit = 50);
    
    // Off-Ramp (Crypto to Fiat)
    Task<OffRampQuote> GetOffRampQuoteAsync(OffRampQuoteRequest request);
    Task<OffRampResult> ExecuteOffRampAsync(OffRampRequest request);
    Task<OffRampStatus> GetOffRampStatusAsync(string orderId);
    Task<IEnumerable<OffRampOrder>> GetOffRampHistoryAsync(string userId, int limit = 50);
    
    // Payment Methods
    Task<IEnumerable<PaymentMethod>> GetSupportedPaymentMethodsAsync(string country, string currency);
    Task<PaymentMethodResult> AddPaymentMethodAsync(AddPaymentMethodRequest request);
    Task<bool> RemovePaymentMethodAsync(string userId, string paymentMethodId);
    Task<IEnumerable<PaymentMethod>> GetUserPaymentMethodsAsync(string userId);
    Task<PaymentMethodResult> VerifyPaymentMethodAsync(string paymentMethodId, VerificationData data);
    
    // Bank Account Management
    Task<BankAccountResult> LinkBankAccountAsync(LinkBankAccountRequest request);
    Task<BankAccountInfo> GetBankAccountAsync(string accountId);
    Task<IEnumerable<BankAccountInfo>> GetLinkedBankAccountsAsync(string userId);
    Task<bool> UnlinkBankAccountAsync(string accountId);
    Task<BankVerificationResult> VerifyBankAccountAsync(string accountId, BankVerificationRequest request);
    
    // Supported Assets & Currencies
    Task<IEnumerable<SupportedAsset>> GetSupportedCryptoAssetsAsync(string? country = null);
    Task<IEnumerable<SupportedCurrency>> GetSupportedFiatCurrenciesAsync(string? country = null);
    Task<IEnumerable<ExchangePair>> GetSupportedPairsAsync();
    
    // Limits & Fees
    Task<UserLimits> GetUserLimitsAsync(string userId);
    Task<FeeStructure> GetFeeStructureAsync(string assetPair, string paymentMethod);
    Task<IEnumerable<TierInfo>> GetTierInfoAsync();
    
    // KYC/Compliance
    Task<KYCStatus> GetKYCStatusAsync(string userId);
    Task<KYCResult> SubmitKYCDocumentsAsync(KYCSubmissionRequest request);
    Task<KYCResult> UpdateKYCLevelAsync(string userId, int targetLevel);
    
    // Webhooks & Notifications
    Task<bool> RegisterWebhookAsync(string userId, string webhookUrl, IEnumerable<string> events);
    Task<bool> UnregisterWebhookAsync(string userId, string webhookId);
}

// On-Ramp Types
public record OnRampQuoteRequest(string FiatCurrency, decimal FiatAmount, string CryptoAsset, string PaymentMethod, string? Country = null);
public record OnRampQuote(string QuoteId, decimal FiatAmount, string FiatCurrency, decimal CryptoAmount, string CryptoAsset, decimal Rate, decimal Fee, decimal TotalCost, DateTime ExpiresAt);
public record OnRampRequest(string UserId, string QuoteId, string PaymentMethodId, string DestinationWallet, string? ReferenceNote = null);
public record OnRampResult(bool Success, string? OrderId, string Status, DateTime? EstimatedCompletion, string? ErrorMessage);
public record OnRampStatus(string OrderId, string Status, decimal FiatAmount, string FiatCurrency, decimal CryptoAmount, string CryptoAsset, string? TxHash, DateTime CreatedAt, DateTime? CompletedAt, string? FailureReason);
public record OnRampOrder(string OrderId, decimal FiatAmount, string FiatCurrency, decimal CryptoAmount, string CryptoAsset, string Status, DateTime CreatedAt);

// Off-Ramp Types
public record OffRampQuoteRequest(string CryptoAsset, decimal CryptoAmount, string FiatCurrency, string PayoutMethod, string? Country = null);
public record OffRampQuote(string QuoteId, decimal CryptoAmount, string CryptoAsset, decimal FiatAmount, string FiatCurrency, decimal Rate, decimal Fee, decimal NetPayout, DateTime ExpiresAt);
public record OffRampRequest(string UserId, string QuoteId, string SourceWallet, string PayoutMethodId, string? ReferenceNote = null);
public record OffRampResult(bool Success, string? OrderId, string Status, DateTime? EstimatedCompletion, string? ErrorMessage);
public record OffRampStatus(string OrderId, string Status, decimal CryptoAmount, string CryptoAsset, decimal FiatAmount, string FiatCurrency, string? TxHash, string? PayoutReference, DateTime CreatedAt, DateTime? CompletedAt, string? FailureReason);
public record OffRampOrder(string OrderId, decimal CryptoAmount, string CryptoAsset, decimal FiatAmount, string FiatCurrency, string Status, DateTime CreatedAt);

// Payment Method Types
public record PaymentMethod(string MethodId, string Type, string Name, string Provider, IEnumerable<string> SupportedCurrencies, decimal MinAmount, decimal MaxAmount, TimeSpan ProcessingTime, decimal FeePercent, decimal FeeFixed, bool IsInstant);
public record AddPaymentMethodRequest(string UserId, string Type, string Provider, Dictionary<string, string> Details);
public record PaymentMethodResult(bool Success, string? MethodId, string? ErrorMessage);
public record VerificationData(string VerificationCode, Dictionary<string, string>? AdditionalData = null);

// Bank Account Types
public record LinkBankAccountRequest(string UserId, string BankName, string AccountNumber, string RoutingNumber, string AccountHolderName, string AccountType, string Country, string Currency);
public record BankAccountResult(bool Success, string? AccountId, string Status, string? ErrorMessage);
public record BankAccountInfo(string AccountId, string UserId, string BankName, string AccountNumberMasked, string AccountHolderName, string AccountType, string Country, string Currency, string Status, DateTime LinkedAt);
public record BankVerificationRequest(decimal Amount1, decimal Amount2);
public record BankVerificationResult(bool Success, string Status, string? ErrorMessage);

// Supported Assets Types
public record SupportedAsset(string Symbol, string Name, string Network, decimal MinAmount, decimal MaxAmount, int Decimals, bool IsEnabled);
public record SupportedCurrency(string Code, string Name, string Symbol, IEnumerable<string> SupportedCountries, decimal MinAmount, decimal MaxAmount, bool IsEnabled);
public record ExchangePair(string FiatCurrency, string CryptoAsset, decimal MinFiat, decimal MaxFiat, decimal MinCrypto, decimal MaxCrypto, bool IsEnabled);

// Limits & Fees Types
public record UserLimits(string UserId, int KYCLevel, decimal DailyLimit, decimal DailyUsed, decimal MonthlyLimit, decimal MonthlyUsed, decimal PerTransactionLimit);
public record FeeStructure(string AssetPair, string PaymentMethod, decimal FeePercent, decimal FeeFixed, decimal MinFee, decimal MaxFee, string FeeCurrency);
public record TierInfo(int Level, string Name, decimal DailyLimit, decimal MonthlyLimit, IEnumerable<string> RequiredDocuments, IEnumerable<string> Features);

// KYC Types
public record KYCStatus(string UserId, int CurrentLevel, int MaxLevel, IEnumerable<string> PendingDocuments, IEnumerable<string> ApprovedDocuments, DateTime? LastUpdated);
public record KYCSubmissionRequest(string UserId, string DocumentType, byte[] DocumentData, string DocumentFormat, Dictionary<string, string>? Metadata = null);
public record KYCResult(bool Success, string Status, string? ErrorMessage);

public record HealthCheckResult(bool IsHealthy, string Version, DateTime Timestamp, int ActiveOrders, IEnumerable<string> SupportedProviders);
public record ServiceRequest(string Operation, Dictionary<string, object> Parameters);
public record ServiceResult(bool Success, string Message, Dictionary<string, object> Data);
