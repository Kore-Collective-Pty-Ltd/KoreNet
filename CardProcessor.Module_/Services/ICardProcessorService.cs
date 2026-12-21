namespace CardProcessor.Module.Services;

public interface ICardProcessorService
{
    // Health
    Task<HealthCheckResult> GetHealthAsync();
    
    // Authorization
    Task<AuthorizationResult> AuthorizeTransactionAsync(AuthorizationRequest request);
    Task<AuthorizationResult> PreAuthorizeAsync(PreAuthorizationRequest request);
    Task<AuthorizationResult> IncrementalAuthAsync(string authorizationId, decimal additionalAmount);
    Task<bool> ReverseAuthorizationAsync(string authorizationId, string reason);
    
    // Capture & Settlement
    Task<CaptureResult> CaptureTransactionAsync(CaptureRequest request);
    Task<CaptureResult> PartialCaptureAsync(string authorizationId, decimal amount);
    Task<SettlementResult> SettleTransactionAsync(string transactionId);
    Task<SettlementBatchResult> SettleBatchAsync(IEnumerable<string> transactionIds);
    
    // Refunds & Reversals
    Task<RefundResult> RefundTransactionAsync(RefundRequest request);
    Task<RefundResult> PartialRefundAsync(string transactionId, decimal amount, string reason);
    Task<ReversalResult> ReverseTransactionAsync(string transactionId, string reason);
    
    // Transaction Management
    Task<TransactionInfo> GetTransactionAsync(string transactionId);
    Task<IEnumerable<TransactionInfo>> GetTransactionsAsync(TransactionQueryRequest query);
    Task<TransactionStatus> GetTransactionStatusAsync(string transactionId);
    
    // Card Verification
    Task<VerificationResult> VerifyCardAsync(VerifyCardRequest request);
    Task<CVVResult> ValidateCVVAsync(string cardToken, string cvv);
    Task<AVSResult> ValidateAVSAsync(string cardToken, AddressInfo address);
    Task<ThreeDSResult> Perform3DSAuthenticationAsync(ThreeDSRequest request);
    
    // Fraud Detection
    Task<FraudCheckResult> CheckFraudAsync(FraudCheckRequest request);
    Task<RiskScore> GetRiskScoreAsync(string transactionId);
    Task<bool> ReportFraudAsync(string transactionId, FraudReport report);
    
    // Recurring Payments
    Task<RecurringResult> SetupRecurringPaymentAsync(RecurringSetupRequest request);
    Task<RecurringInfo> GetRecurringPaymentAsync(string recurringId);
    Task<bool> CancelRecurringPaymentAsync(string recurringId);
    Task<RecurringResult> ProcessRecurringPaymentAsync(string recurringId);
    
    // Merchant Operations
    Task<MerchantInfo> GetMerchantInfoAsync(string merchantId);
    Task<IEnumerable<MerchantTerminal>> GetMerchantTerminalsAsync(string merchantId);
    Task<TerminalStatus> GetTerminalStatusAsync(string terminalId);
    
    // Reporting
    Task<ProcessingReport> GenerateReportAsync(ReportRequest request);
    Task<SettlementReport> GetSettlementReportAsync(string settlementId);
}

// Authorization Types
public record AuthorizationRequest(string CardToken, decimal Amount, string Currency, string MerchantId, string? OrderId = null, Dictionary<string, object>? Metadata = null);
public record PreAuthorizationRequest(string CardToken, decimal Amount, string Currency, string MerchantId, int HoldDays = 7);
public record AuthorizationResult(bool Success, string? AuthorizationId, string? AuthorizationCode, string Status, decimal AuthorizedAmount, DateTime? ExpiresAt, string? ErrorCode, string? ErrorMessage);

// Capture Types
public record CaptureRequest(string AuthorizationId, decimal? Amount = null, string? OrderId = null);
public record CaptureResult(bool Success, string? TransactionId, decimal CapturedAmount, string Status, string? ErrorMessage);
public record SettlementResult(bool Success, string? SettlementId, decimal SettledAmount, DateTime? SettledAt, string? ErrorMessage);
public record SettlementBatchResult(bool Success, string? BatchId, int TotalTransactions, int SuccessfulTransactions, decimal TotalAmount, string? ErrorMessage);

// Refund Types
public record RefundRequest(string TransactionId, decimal? Amount = null, string Reason = "customer_request");
public record RefundResult(bool Success, string? RefundId, decimal RefundedAmount, string Status, string? ErrorMessage);
public record ReversalResult(bool Success, string? ReversalId, string Status, string? ErrorMessage);

// Transaction Types
public record TransactionInfo(string TransactionId, string Type, string CardTokenLast4, decimal Amount, string Currency, string Status, string MerchantId, DateTime CreatedAt, DateTime? SettledAt, Dictionary<string, object> Metadata);
public record TransactionQueryRequest(string? MerchantId = null, string? CardToken = null, DateTime? From = null, DateTime? To = null, string? Status = null, string? Type = null, int Limit = 50, int Offset = 0);
public record TransactionStatus(string TransactionId, string Status, string? AuthorizationCode, decimal Amount, decimal? SettledAmount, DateTime LastUpdated);

// Verification Types
public record VerifyCardRequest(string CardToken, decimal? Amount = null, string? Currency = null);
public record VerificationResult(bool Success, bool IsValid, string? CardBrand, string? CardType, string? IssuingBank, string? Country, string? ErrorMessage);
public record CVVResult(bool IsValid, string? ErrorMessage);
public record AVSResult(bool IsValid, string AddressMatch, string ZipMatch, string? ErrorMessage);
public record AddressInfo(string Street, string City, string State, string ZipCode, string Country);
public record ThreeDSRequest(string CardToken, decimal Amount, string Currency, string MerchantId, string ReturnUrl);
public record ThreeDSResult(bool Success, string? AuthenticationId, string Status, string? AcsUrl, string? PaReq, string? ErrorMessage);

// Fraud Types
public record FraudCheckRequest(string CardToken, decimal Amount, string Currency, string MerchantId, string? IpAddress = null, string? DeviceId = null, Dictionary<string, object>? AdditionalData = null);
public record FraudCheckResult(bool IsApproved, string Decision, double RiskScore, IEnumerable<string> RiskFactors, string? RecommendedAction);
public record RiskScore(string TransactionId, double Score, string Level, IEnumerable<string> Factors);
public record FraudReport(string Type, string Description, DateTime OccurredAt, Dictionary<string, object>? Evidence = null);

// Recurring Types
public record RecurringSetupRequest(string CardToken, decimal Amount, string Currency, string MerchantId, string Frequency, DateTime StartDate, DateTime? EndDate = null);
public record RecurringResult(bool Success, string? RecurringId, DateTime? NextPaymentDate, string? ErrorMessage);
public record RecurringInfo(string RecurringId, string CardTokenLast4, decimal Amount, string Currency, string Frequency, string Status, DateTime NextPaymentDate, DateTime? EndDate);

// Merchant Types
public record MerchantInfo(string MerchantId, string Name, string MCC, string Status, IEnumerable<string> SupportedCurrencies, DateTime CreatedAt);
public record MerchantTerminal(string TerminalId, string MerchantId, string Type, string Status, DateTime LastActivity);
public record TerminalStatus(string TerminalId, bool IsOnline, DateTime LastHeartbeat, int TransactionsToday);

// Reporting Types
public record ReportRequest(string ReportType, DateTime From, DateTime To, string? MerchantId = null, string Format = "pdf");
public record ProcessingReport(string ReportId, byte[] Content, string Format, DateTime GeneratedAt);
public record SettlementReport(string SettlementId, decimal TotalAmount, int TransactionCount, IEnumerable<SettlementItem> Items, DateTime SettledAt);
public record SettlementItem(string TransactionId, decimal Amount, string Currency, string Status);

public record HealthCheckResult(bool IsHealthy, string Version, DateTime Timestamp, int ActiveTerminals, long TransactionsProcessedToday);
