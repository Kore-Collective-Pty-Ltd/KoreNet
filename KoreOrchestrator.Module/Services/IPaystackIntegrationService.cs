namespace KoreOrchestrator.Module.Services;

/// <summary>
/// </summary>
public interface IPaystackIntegrationService
{
    /// <summary>
    /// </summary>
    Task<PaystackOrchestrationResult> InitializePaymentAsync(string email, decimal amount, string currency, string reference, CancellationToken ct = default);
    
    /// <summary>
    /// </summary>
    Task<PaystackOrchestrationResult> VerifyPaymentAsync(string reference, CancellationToken ct = default);
    
    /// <summary>
    /// </summary>
    Task<PaystackOrchestrationResult> ExecuteTransferAsync(string recipient, decimal amount, string currency, string reason, CancellationToken ct = default);
    
    /// <summary>
    /// </summary>
    Task<PaystackBulkOrchestrationResult> ProcessBulkTransfersAsync(List<PaystackTransferRequest> transfers, CancellationToken ct = default);
    
    /// <summary>
    /// </summary>
    Task<PaystackOrchestrationResult> CreateVirtualAccountAsync(string customerId, string preferredBank, CancellationToken ct = default);
    
    /// <summary>
    /// </summary>
    Task<PaystackOrchestrationResult> ProcessWebhookAsync(string signature, string payload, string eventType, CancellationToken ct = default);
    
    /// <summary>
    /// </summary>
    Task<PaystackStatusResult> GetPaymentStatusAsync(string reference, CancellationToken ct = default);
    
    /// <summary>
    /// </summary>
    Task<PaystackReconciliationResult> ReconcilePaymentsAsync(DateTime from, DateTime to, CancellationToken ct = default);
    
    /// <summary>
    /// </summary>
    Task<PaystackReportResult> GeneratePaymentReportAsync(DateTime from, DateTime to, CancellationToken ct = default);
    
    /// <summary>
    /// </summary>
    Task<PaystackComplianceResult> ValidateComplianceAsync(string transactionId, CancellationToken ct = default);
}

public class PaystackOrchestrationResult
{
    public bool Success { get; set; }
    public string Message { get; set; } = string.Empty;
    public string Reference { get; set; } = string.Empty;
    public string TransactionId { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Currency { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public string AuthorizationUrl { get; set; } = string.Empty;
    public string LickSignature { get; set; } = string.Empty;
    public string AuditTrailId { get; set; } = string.Empty;
    public Dictionary<string, string> Metadata { get; set; } = new();
}

public class PaystackBulkOrchestrationResult
{
    public bool Success { get; set; }
    public string Message { get; set; } = string.Empty;
    public string BatchId { get; set; } = string.Empty;
    public int TotalTransfers { get; set; }
    public int SuccessfulTransfers { get; set; }
    public int FailedTransfers { get; set; }
    public List<PaystackOrchestrationResult> Results { get; set; } = new();
}

public class PaystackStatusResult
{
    public bool Success { get; set; }
    public string Reference { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Currency { get; set; } = string.Empty;
    public DateTime? PaidAt { get; set; }
    public string Channel { get; set; } = string.Empty;
    public Dictionary<string, string> CrossModuleData { get; set; } = new();
}

public class PaystackReconciliationResult
{
    public bool Success { get; set; }
    public string Message { get; set; } = string.Empty;
    public int TotalTransactions { get; set; }
    public int ReconciledTransactions { get; set; }
    public int DiscrepancyCount { get; set; }
    public decimal TotalAmount { get; set; }
    public List<PaystackDiscrepancy> Discrepancies { get; set; } = new();
}

public class PaystackDiscrepancy
{
    public string Reference { get; set; } = string.Empty;
    public string Reason { get; set; } = string.Empty;
    public decimal Amount { get; set; }
}

public class PaystackReportResult
{
    public bool Success { get; set; }
    public string ReportId { get; set; } = string.Empty;
    public DateTime From { get; set; }
    public DateTime To { get; set; }
    public int TotalTransactions { get; set; }
    public decimal TotalVolume { get; set; }
    public decimal SuccessfulVolume { get; set; }
    public decimal FailedVolume { get; set; }
    public Dictionary<string, int> TransactionsByChannel { get; set; } = new();
    public Dictionary<string, decimal> VolumeByChannel { get; set; } = new();
}

public class PaystackComplianceResult
{
    public bool Success { get; set; }
    public string Message { get; set; } = string.Empty;
    public bool IsCompliant { get; set; }
    public List<string> ComplianceChecks { get; set; } = new();
    public Dictionary<string, bool> CheckResults { get; set; } = new();
}

public class PaystackTransferRequest
{
    public Dictionary<string, string> Metadata { get; set; } = new();

    public string Recipient { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Currency { get; set; } = "NGN";
    public string Reason { get; set; } = string.Empty;
    public string Reference { get; set; } = string.Empty;
}
