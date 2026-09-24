namespace KoreVault.CreditReconciliation.Models;

public class ReconciliationReport
{
    public Guid Id { get; set; } = Guid.NewGuid();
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
