namespace KorePay.Module.Services;

public interface IKorePayService
{
    Task<ServiceResult> ProcessAsync(ServiceRequest request, CancellationToken cancellationToken = default);
    Task<HealthCheckResult> GetHealthAsync();
    
    // Payment initiation
    Task<InitiatePaymentResult> InitiatePaymentAsync(InitiatePaymentRequest request, CancellationToken ct = default);
    Task<GetPaymentResult> GetPaymentAsync(string paymentId, CancellationToken ct = default);
    Task<CancelPaymentResult> CancelPaymentAsync(CancelPaymentRequest request, CancellationToken ct = default);
    Task<QueryPaymentsResult> QueryPaymentsAsync(QueryPaymentsRequest request, CancellationToken ct = default);
    
    // Payment processing
    Task<ProcessPaymentResult> ProcessPaymentAsync(ProcessPaymentRequest request, CancellationToken ct = default);
    Task<ConfirmPaymentResult> ConfirmPaymentAsync(ConfirmPaymentRequest request, CancellationToken ct = default);
    Task<RefundPaymentResult> RefundPaymentAsync(RefundPaymentRequest request, CancellationToken ct = default);
    
    // Batch operations
    Task<CreatePaymentBatchResult> CreatePaymentBatchAsync(CreatePaymentBatchRequest request, CancellationToken ct = default);
    Task<ProcessPaymentBatchResult> ProcessPaymentBatchAsync(ProcessPaymentBatchRequest request, CancellationToken ct = default);
    Task<GetBatchStatusResult> GetBatchStatusAsync(string batchId, CancellationToken ct = default);
    
    // Payment methods
    Task<AddPaymentMethodResult> AddPaymentMethodAsync(AddPaymentMethodRequest request, CancellationToken ct = default);
    Task<GetPaymentMethodsResult> GetPaymentMethodsAsync(string accountId, CancellationToken ct = default);
    Task<RemovePaymentMethodResult> RemovePaymentMethodAsync(string methodId, CancellationToken ct = default);
    
    // Reconciliation
    Task<ReconcilePaymentsResult> ReconcilePaymentsAsync(ReconcilePaymentsRequest request, CancellationToken ct = default);
    Task<GetReconciliationReportResult> GetReconciliationReportAsync(GetReconciliationReportRequest request, CancellationToken ct = default);
    
    // Documentation
    Task<GeneratePaymentConfirmationResult> GeneratePaymentConfirmationAsync(GeneratePaymentConfirmationRequest request, CancellationToken ct = default);
    Task<GenerateMT103Result> GenerateMT103Async(GenerateMT103Request request, CancellationToken ct = default);
}

// Common records
public record ServiceRequest(string Operation, Dictionary<string, object> Parameters);
public record ServiceResult(bool Success, string Message, Dictionary<string, object> Data);
public record HealthCheckResult(bool IsHealthy, string Version, DateTime Timestamp);

// Payment initiation records
public record InitiatePaymentRequest(string PayerId, string PayeeId, decimal Amount, string Currency, string PaymentType, string PaymentMethod, string Reference, string Description, DateTime? ScheduledDate, Dictionary<string, string> Metadata);
public record InitiatePaymentResult(bool Success, string PaymentId, string Status, string Uetr, DateTime CreatedAt, string? ErrorMessage);

public record GetPaymentResult(bool Success, string PaymentId, string PayerId, string PayeeId, decimal Amount, string Currency, string PaymentType, string PaymentMethod, string Status, string Uetr, string Reference, string Description, DateTime CreatedAt, DateTime? ProcessedAt, DateTime? CompletedAt, string? ErrorMessage);

public record CancelPaymentRequest(string PaymentId, string Reason);
public record CancelPaymentResult(bool Success, string PaymentId, DateTime CancelledAt, string? ErrorMessage);

public record QueryPaymentsRequest(string? PayerId, string? PayeeId, string? Status, string? PaymentType, DateTime? StartDate, DateTime? EndDate, int PageSize, string? PageToken);
public record QueryPaymentsResult(bool Success, List<PaymentSummaryDto> Payments, string? NextPageToken, int TotalCount, string? ErrorMessage);
public record PaymentSummaryDto(string PaymentId, string PayerId, string PayeeId, decimal Amount, string Currency, string Status, DateTime CreatedAt);

// Payment processing records
public record ProcessPaymentRequest(string PaymentId, string Processor, Dictionary<string, string> ProcessingOptions);
public record ProcessPaymentResult(bool Success, string PaymentId, string TransactionId, string ProcessorReference, string Status, DateTime ProcessedAt, string? ErrorMessage);

public record ConfirmPaymentRequest(string PaymentId, string ConfirmationCode);
public record ConfirmPaymentResult(bool Success, string PaymentId, string Status, DateTime ConfirmedAt, string? ErrorMessage);

public record RefundPaymentRequest(string PaymentId, decimal Amount, string Reason);
public record RefundPaymentResult(bool Success, string RefundId, string PaymentId, decimal RefundedAmount, string Status, DateTime RefundedAt, string? ErrorMessage);

// Batch operation records
public record CreatePaymentBatchRequest(string BatchName, string BatchType, List<BatchPaymentItemDto> Payments, DateTime? ScheduledDate);
public record BatchPaymentItemDto(string PayerId, string PayeeId, decimal Amount, string Currency, string Reference);
public record CreatePaymentBatchResult(bool Success, string BatchId, int PaymentCount, decimal TotalAmount, DateTime CreatedAt, string? ErrorMessage);

public record ProcessPaymentBatchRequest(string BatchId);
public record ProcessPaymentBatchResult(bool Success, string BatchId, int ProcessedCount, int FailedCount, string Status, DateTime ProcessedAt, string? ErrorMessage);

public record GetBatchStatusResult(bool Success, string BatchId, string BatchName, string Status, int TotalPayments, int ProcessedPayments, int FailedPayments, decimal TotalAmount, decimal ProcessedAmount, DateTime CreatedAt, DateTime? CompletedAt, string? ErrorMessage);

// Payment method records
public record AddPaymentMethodRequest(string AccountId, string MethodType, string Provider, Dictionary<string, string> Details, bool SetAsDefault);
public record AddPaymentMethodResult(bool Success, string MethodId, DateTime AddedAt, string? ErrorMessage);

public record GetPaymentMethodsResult(bool Success, List<PaymentMethodDto> Methods, string? ErrorMessage);
public record PaymentMethodDto(string MethodId, string MethodType, string Provider, string DisplayName, bool IsDefault, DateTime AddedAt);

public record RemovePaymentMethodResult(bool Success, DateTime RemovedAt, string? ErrorMessage);

// Reconciliation records
public record ReconcilePaymentsRequest(DateTime StartDate, DateTime EndDate, string? AccountId);
public record ReconcilePaymentsResult(bool Success, string ReconciliationId, int MatchedCount, int UnmatchedCount, decimal MatchedAmount, decimal UnmatchedAmount, List<string> Discrepancies, DateTime ReconciledAt, string? ErrorMessage);

public record GetReconciliationReportRequest(string ReconciliationId, string Format);
public record GetReconciliationReportResult(bool Success, string ReportId, string ReportUrl, DateTime GeneratedAt, string? ErrorMessage);

// Documentation records
public record GeneratePaymentConfirmationRequest(string PaymentId, string Format, bool IncludeMT103);
public record GeneratePaymentConfirmationResult(bool Success, string DocumentId, string DocumentUrl, DateTime GeneratedAt, string? ErrorMessage);

public record GenerateMT103Request(string PaymentId, string SenderBic, string ReceiverBic);
public record GenerateMT103Result(bool Success, string MT103Content, string Uetr, DateTime GeneratedAt, string? ErrorMessage);
