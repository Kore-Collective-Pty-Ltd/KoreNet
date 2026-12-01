namespace KoreNow.Module.Services;

public interface IKoreNowService
{
    // Health
    Task<HealthStatus> GetHealthAsync();
    
    // Real-Time Payment Processing
    Task<PaymentResult> InitiateInstantPaymentAsync(InstantPaymentRequest request);
    Task<PaymentResult> ProcessRealTimeTransferAsync(RealTimeTransferRequest request);
    Task<PaymentStatus> GetPaymentStatusAsync(string paymentId);
    Task<IEnumerable<PaymentInfo>> GetRecentPaymentsAsync(string walletId, int limit = 50);
    
    // Instant Settlement
    Task<SettlementResult> SettleInstantlyAsync(SettlementRequest request);
    Task<SettlementStatus> GetSettlementStatusAsync(string settlementId);
    Task<IEnumerable<SettlementInfo>> GetPendingSettlementsAsync();
    
    // Real-Time Notifications
    Task<bool> SubscribeToPaymentUpdatesAsync(string walletId, string webhookUrl);
    Task<bool> UnsubscribeFromPaymentUpdatesAsync(string walletId);
    Task<NotificationResult> SendPaymentNotificationAsync(PaymentNotification notification);
    
    // Instant Balance Operations
    Task<BalanceInfo> GetRealTimeBalanceAsync(string walletId);
    Task<IEnumerable<BalanceChange>> GetBalanceChangesAsync(string walletId, DateTime since);
    Task<ReserveResult> ReserveBalanceAsync(string walletId, decimal amount, string reason, int expirySeconds = 300);
    Task<bool> ReleaseReserveAsync(string reserveId);
    
    // Payment Rails
    Task<IEnumerable<PaymentRail>> GetAvailableRailsAsync(string sourceCurrency, string destinationCurrency);
    Task<RailStatus> GetRailStatusAsync(string railId);
    Task<FeeEstimate> EstimateFeesAsync(FeeEstimateRequest request);
    
    // QR Code Payments
    Task<QRCodeResult> GeneratePaymentQRAsync(QRPaymentRequest request);
    Task<PaymentResult> ProcessQRPaymentAsync(string qrCode, string payerWalletId);
    
    // Request to Pay
    Task<PaymentRequestResult> CreatePaymentRequestAsync(PaymentRequestCreate request);
    Task<PaymentRequestInfo> GetPaymentRequestAsync(string requestId);
    Task<PaymentResult> FulfillPaymentRequestAsync(string requestId, string payerWalletId);
    Task<bool> CancelPaymentRequestAsync(string requestId);
    
    // Recurring Payments
    Task<RecurringResult> SetupRecurringPaymentAsync(RecurringPaymentRequest request);
    Task<RecurringInfo> GetRecurringPaymentAsync(string recurringId);
    Task<bool> CancelRecurringPaymentAsync(string recurringId);
    Task<IEnumerable<RecurringInfo>> ListRecurringPaymentsAsync(string walletId);
}

// Payment Types
public record InstantPaymentRequest(string FromWalletId, string ToWalletId, decimal Amount, string Currency, string? Reference = null, string? Memo = null);
public record RealTimeTransferRequest(string FromWalletId, string ToAccount, string ToBankCode, decimal Amount, string Currency, string BeneficiaryName, string? Reference = null);
public record PaymentResult(bool Success, string? PaymentId, string? TransactionRef, decimal? Fee, DateTime Timestamp, string? ErrorMessage);
// Status is the upstream-reported convergence/state label only — it is NOT a
// settlement claim. EvidenceClass names the highest Common.Fabric
// SettlementTruth.SettlementEvidenceClass honestly supported by recorded
// evidence (TransportAck/RailSettlement/DestinationPosting/BeneficiaryCredit/
// EndToEndCompletion, or "UNOBSERVED"). BeneficiaryCredit is "VERIFIED" only
// when an authenticated, authoritative beneficiary-credit evidence fact exists
// in the settlement-evidence register; otherwise "UNVERIFIED".
public record PaymentStatus(string PaymentId, string Status, decimal? Amount, string? Currency, DateTime? InitiatedAt, DateTime? CompletedAt, string? FailureReason,
    string? SettlementFinal = null, string? BankReceived = null, string? BankAccepted = null,
    System.Text.Json.JsonElement? Evidence = null, string? CorrelationId = null,
    string? EvidenceClass = null, string? BeneficiaryCredit = null);
public record PaymentInfo(string PaymentId, string FromWalletId, string ToWalletId, decimal Amount, string Currency, string Status, DateTime Timestamp);

// Settlement Types
public record SettlementRequest(string PaymentId, string SettlementRail, bool Expedited = false);
public record SettlementResult(bool Success, string? SettlementId, DateTime? SettledAt, string? ErrorMessage);
public record SettlementStatus(string SettlementId, string Status, string? Rail, DateTime? InitiatedAt, DateTime? CompletedAt);
public record SettlementInfo(string SettlementId, string PaymentId, decimal Amount, string Currency, string Status, DateTime InitiatedAt);

// Notification Types
public record PaymentNotification(string WalletId, string PaymentId, string Type, string Message, Dictionary<string, object>? Data = null);
public record NotificationResult(bool Success, string? NotificationId, string? ErrorMessage);

// Balance Types
public record BalanceInfo(string WalletId, decimal Available, decimal Reserved, decimal Pending, decimal Total, DateTime AsOf);
public record BalanceChange(string ChangeId, decimal Amount, string Type, string Reference, DateTime Timestamp);
public record ReserveResult(bool Success, string? ReserveId, decimal Amount, DateTime ExpiresAt, string? ErrorMessage);

// Payment Rail Types
public record PaymentRail(string RailId, string Name, string Type, IEnumerable<string> SupportedCurrencies, decimal MinAmount, decimal MaxAmount, TimeSpan TypicalSettlementTime, bool IsAvailable);
public record RailStatus(string RailId, bool IsOperational, string? MaintenanceMessage, DateTime? NextMaintenanceWindow);
public record FeeEstimateRequest(string FromWalletId, string ToWalletId, decimal Amount, string Currency, string? PreferredRail = null);
public record FeeEstimate(decimal NetworkFee, decimal ServiceFee, decimal TotalFee, string FeeCurrency, string Rail, TimeSpan EstimatedTime);

// QR Payment Types
public record QRPaymentRequest(string PayeeWalletId, decimal? Amount = null, string? Currency = null, string? Reference = null, int ExpiryMinutes = 15);
public record QRCodeResult(bool Success, string? QRCode, string? QRImageBase64, DateTime ExpiresAt, string? ErrorMessage);

// Payment Request Types
public record PaymentRequestCreate(string PayeeWalletId, decimal Amount, string Currency, string Description, DateTime? ExpiresAt = null);
public record PaymentRequestResult(bool Success, string? RequestId, string? PaymentLink, string? ErrorMessage);
public record PaymentRequestInfo(string RequestId, string PayeeWalletId, decimal Amount, string Currency, string Description, string Status, DateTime CreatedAt, DateTime? ExpiresAt);

// Recurring Payment Types
public record RecurringPaymentRequest(string FromWalletId, string ToWalletId, decimal Amount, string Currency, string Frequency, DateTime StartDate, DateTime? EndDate = null, string? Reference = null);
public record RecurringResult(bool Success, string? RecurringId, DateTime? NextPaymentDate, string? ErrorMessage);
public record RecurringInfo(string RecurringId, string FromWalletId, string ToWalletId, decimal Amount, string Currency, string Frequency, string Status, DateTime NextPaymentDate, DateTime? EndDate);

public record HealthStatus(bool IsHealthy, string Version, DateTime Timestamp, int ActivePayments, long TotalProcessedToday);
