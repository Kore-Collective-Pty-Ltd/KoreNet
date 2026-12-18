using System;
using System.Collections.Generic;

namespace KoreOrchestrator.Module.Models;

/// <summary>
/// </summary>
public class PaystackDashboardSummary
{
    public string Period { get; set; } = string.Empty;
    public DateTime From { get; set; }
    public DateTime To { get; set; }
    public PaystackMetrics Metrics { get; set; } = new();
    public List<PaystackChannelMetrics> ChannelBreakdown { get; set; } = new();
    public List<PaystackCurrencyMetrics> CurrencyBreakdown { get; set; } = new();
    public List<PaystackTransactionTrend> Trends { get; set; } = new();
    public PaystackComplianceMetrics Compliance { get; set; } = new();
    public PaystackSecurityMetrics Security { get; set; } = new();
}

public class PaystackMetrics
{
    public int TotalTransactions { get; set; }
    public int SuccessfulTransactions { get; set; }
    public int FailedTransactions { get; set; }
    public int PendingTransactions { get; set; }
    public decimal TotalVolume { get; set; }
    public decimal SuccessfulVolume { get; set; }
    public decimal FailedVolume { get; set; }
    public decimal AverageTransactionValue { get; set; }
    public decimal SuccessRate { get; set; }
    public int TotalCustomers { get; set; }
    public int ActiveCustomers { get; set; }
    public int TotalTransfers { get; set; }
    public int TotalRefunds { get; set; }
    public decimal TotalRefundAmount { get; set; }
}

public class PaystackChannelMetrics
{
    public string Channel { get; set; } = string.Empty;
    public int TransactionCount { get; set; }
    public decimal Volume { get; set; }
    public decimal SuccessRate { get; set; }
    public decimal AverageValue { get; set; }
}

public class PaystackCurrencyMetrics
{
    public string Currency { get; set; } = string.Empty;
    public int TransactionCount { get; set; }
    public decimal Volume { get; set; }
    public decimal SuccessRate { get; set; }
}

public class PaystackTransactionTrend
{
    public DateTime Date { get; set; }
    public int TransactionCount { get; set; }
    public decimal Volume { get; set; }
    public decimal SuccessRate { get; set; }
}

public class PaystackComplianceMetrics
{
    public int TotalComplianceChecks { get; set; }
    public int PassedChecks { get; set; }
    public int FailedChecks { get; set; }
    public decimal ComplianceRate { get; set; }
    public List<PaystackComplianceIssue> RecentIssues { get; set; } = new();
}

public class PaystackComplianceIssue
{
    public string TransactionId { get; set; } = string.Empty;
    public string IssueType { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public DateTime DetectedAt { get; set; }
    public string Status { get; set; } = string.Empty;
}

public class PaystackSecurityMetrics
{
    public int TotalSecurityChecks { get; set; }
    public int PassedChecks { get; set; }
    public int FailedChecks { get; set; }
    public int SuspiciousTransactions { get; set; }
    public int BlockedTransactions { get; set; }
    public List<PaystackSecurityIncident> RecentIncidents { get; set; } = new();
}

public class PaystackSecurityIncident
{
    public string IncidentId { get; set; } = string.Empty;
    public string Type { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public string Severity { get; set; } = string.Empty;
    public DateTime DetectedAt { get; set; }
    public string Status { get; set; } = string.Empty;
}

public class PaystackTransactionDetails
{
    public string TransactionId { get; set; } = string.Empty;
    public string Reference { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Currency { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public string Channel { get; set; } = string.Empty;
    public DateTime CreatedAt { get; set; }
    public DateTime? PaidAt { get; set; }
    public PaystackCustomerInfo Customer { get; set; } = new();
    public Dictionary<string, string> Metadata { get; set; } = new();
    public PaystackAuditInfo Audit { get; set; } = new();
    public PaystackCrossModuleInfo CrossModule { get; set; } = new();
}

public class PaystackCustomerInfo
{
    public string CustomerCode { get; set; } = string.Empty;
    public string Email { get; set; } = string.Empty;
    public string FirstName { get; set; } = string.Empty;
    public string LastName { get; set; } = string.Empty;
    public string Phone { get; set; } = string.Empty;
}

public class PaystackAuditInfo
{
    public string AuditTrailId { get; set; } = string.Empty;
    public string LickSignature { get; set; } = string.Empty;
    public string ComplianceId { get; set; } = string.Empty;
    public List<PaystackAuditEntry> AuditTrail { get; set; } = new();
}

public class PaystackAuditEntry
{
    public string Action { get; set; } = string.Empty;
    public string Actor { get; set; } = string.Empty;
    public DateTime Timestamp { get; set; }
    public Dictionary<string, string> Details { get; set; } = new();
}

public class PaystackCrossModuleInfo
{
    public string PulseStatus { get; set; } = string.Empty;
    public string GuardSecurityLevel { get; set; } = string.Empty;
    public bool TreasuryRecorded { get; set; }
    public string ComplianceStatus { get; set; } = string.Empty;
}

public class PaystackReconciliationReport
{
    public string ReportId { get; set; } = string.Empty;
    public DateTime From { get; set; }
    public DateTime To { get; set; }
    public int TotalTransactions { get; set; }
    public int ReconciledTransactions { get; set; }
    public int DiscrepancyCount { get; set; }
    public decimal TotalAmount { get; set; }
    public decimal ReconciledAmount { get; set; }
    public decimal DiscrepancyAmount { get; set; }
    public List<PaystackDiscrepancyDetail> Discrepancies { get; set; } = new();
    public DateTime GeneratedAt { get; set; }
}

public class PaystackDiscrepancyDetail
{
    public string Reference { get; set; } = string.Empty;
    public string TransactionId { get; set; } = string.Empty;
    public string Reason { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Currency { get; set; } = string.Empty;
    public DateTime DetectedAt { get; set; }
    public string Status { get; set; } = string.Empty;
}

public class PaystackAnalyticsReport
{
    public string ReportId { get; set; } = string.Empty;
    public DateTime From { get; set; }
    public DateTime To { get; set; }
    public PaystackMetrics OverallMetrics { get; set; } = new();
    public List<PaystackChannelMetrics> ChannelAnalytics { get; set; } = new();
    public List<PaystackCurrencyMetrics> CurrencyAnalytics { get; set; } = new();
    public List<PaystackTransactionTrend> DailyTrends { get; set; } = new();
    public List<PaystackTransactionTrend> HourlyTrends { get; set; } = new();
    public PaystackCustomerAnalytics CustomerAnalytics { get; set; } = new();
    public PaystackPerformanceMetrics Performance { get; set; } = new();
    public DateTime GeneratedAt { get; set; }
}

public class PaystackCustomerAnalytics
{
    public int TotalCustomers { get; set; }
    public int NewCustomers { get; set; }
    public int ActiveCustomers { get; set; }
    public int ReturnCustomers { get; set; }
    public decimal AverageCustomerValue { get; set; }
    public decimal CustomerRetentionRate { get; set; }
}

public class PaystackPerformanceMetrics
{
    public decimal AverageResponseTime { get; set; }
    public decimal SuccessRate { get; set; }
    public decimal FailureRate { get; set; }
    public decimal AverageSettlementTime { get; set; }
    public int TotalApiCalls { get; set; }
    public int FailedApiCalls { get; set; }
}
