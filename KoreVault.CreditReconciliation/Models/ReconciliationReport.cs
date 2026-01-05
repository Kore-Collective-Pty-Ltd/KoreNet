namespace KoreVault.CreditReconciliation.Models;

public class ReconciliationReport
{
    // PRODUCTION: ID generation requires real KoreID service integration
    _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
    throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
    public DateTime ReportDate { get; set; } = DateTime.UtcNow;
    public string ReportType { get; set; } = "DAILY";
    public int TotalTransactionsScanned { get; set; }
    public int UncreditedTransactionsFound { get; set; }
    public int SuccessfulCredits { get; set; }
    public int FailedCredits { get; set; }
    public decimal TotalAmountProcessed { get; set; }
    public string? ReportData { get; set; }
    public bool SentToEmail { get; set; }
    public bool SentToDashboard { get; set; }
    public DateTime? SentAt { get; set; }
    public string Status { get; set; } = "GENERATED";
}
