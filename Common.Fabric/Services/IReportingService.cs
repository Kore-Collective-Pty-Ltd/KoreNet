using System;
using System.Collections.Generic;
using System.Threading.Tasks;

namespace Common.Fabric.Services
{
    public interface IReportingService
    {
        Task<ReportResult> GenerateTransactionReportAsync(TransactionReportRequest request);
        Task<ReportResult> GenerateComplianceReportAsync(ComplianceReportRequest request);
        Task<ReportResult> GenerateVaultStatusReportAsync(VaultStatusReportRequest request);
        Task<ReportResult> GenerateAuditReportAsync(AuditReportRequest request);
        Task<List<ReportTemplate>> GetAvailableTemplatesAsync();
        Task<bool> ScheduleReportAsync(ScheduledReportConfig config);
        Task<ReportDeliveryResult> DeliverReportAsync(string reportId, ReportDeliveryOptions options);
        Task<List<ReportSummary>> GetReportHistoryAsync(string reportType, DateTime fromDate, DateTime toDate);
    }

    public class TransactionReportRequest
    {
        public DateTime FromDate { get; set; }
        public DateTime ToDate { get; set; }
        public string VaultId { get; set; } = string.Empty;
        public List<string> TransactionTypes { get; set; } = new();
        public string Currency { get; set; } = string.Empty;
        public decimal? MinAmount { get; set; }
        public decimal? MaxAmount { get; set; }
        public string ReportFormat { get; set; } = "PDF";
        public bool IncludeDetails { get; set; } = true;
    }

    public class ComplianceReportRequest
    {
        public DateTime FromDate { get; set; }
        public DateTime ToDate { get; set; }
        public string Region { get; set; } = string.Empty;
        public List<string> ComplianceTypes { get; set; } = new();
        public string ReportFormat { get; set; } = "PDF";
        public bool IncludeViolations { get; set; } = true;
        public bool IncludeRecommendations { get; set; } = true;
    }

    public class VaultStatusReportRequest
    {
        public List<string> VaultIds { get; set; } = new();
        public DateTime AsOfDate { get; set; }
        public bool IncludeBalances { get; set; } = true;
        public bool IncludeTransactions { get; set; } = true;
        public bool IncludeCards { get; set; } = true;
        public string ReportFormat { get; set; } = "PDF";
    }

    public class AuditReportRequest
    {
        public DateTime FromDate { get; set; }
        public DateTime ToDate { get; set; }
        public string UserId { get; set; } = string.Empty;
        public List<string> ActionTypes { get; set; } = new();
        public string ReportFormat { get; set; } = "PDF";
        public bool IncludeMerkleProofs { get; set; } = false;
    }

    public class ReportResult
    {
        public string ReportId { get; set; } = string.Empty;
        public string ReportType { get; set; } = string.Empty;
        public string Format { get; set; } = string.Empty;
        public byte[] Content { get; set; } = Array.Empty<byte>();
        public string FileName { get; set; } = string.Empty;
        public DateTime GeneratedAt { get; set; }
        public ReportMetadata Metadata { get; set; } = new();
        public bool Success { get; set; }
        public List<string> Errors { get; set; } = new();
    }

    public class ReportMetadata
    {
        public int TotalRecords { get; set; }
        public DateTime FromDate { get; set; }
        public DateTime ToDate { get; set; }
        public string GeneratedBy { get; set; } = string.Empty;
        public Dictionary<string, object> AdditionalData { get; set; } = new();
    }

    public class ReportTemplate
    {
        public string TemplateId { get; set; } = string.Empty;
        public string Name { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
        public string ReportType { get; set; } = string.Empty;
        public List<string> SupportedFormats { get; set; } = new();
        public Dictionary<string, object> Parameters { get; set; } = new();
    }

    public class ScheduledReportConfig
    {
        public string ScheduleId { get; set; } = string.Empty;
        public string ReportType { get; set; } = string.Empty;
        public string CronExpression { get; set; } = string.Empty;
        public Dictionary<string, object> Parameters { get; set; } = new();
        public ReportDeliveryOptions DeliveryOptions { get; set; } = new();
        public bool IsEnabled { get; set; }
        public DateTime NextRunTime { get; set; }
    }

    public class ReportDeliveryOptions
    {
        public List<string> EmailRecipients { get; set; } = new();
        public string TeamsChannel { get; set; } = string.Empty;
        public string WebhookUrl { get; set; } = string.Empty;
        public bool SaveToStorage { get; set; } = true;
        public string StoragePath { get; set; } = string.Empty;
    }

    public class ReportDeliveryResult
    {
        public string ReportId { get; set; } = string.Empty;
        public bool Success { get; set; }
        public List<string> DeliveredTo { get; set; } = new();
        public List<string> FailedDeliveries { get; set; } = new();
        public DateTime DeliveredAt { get; set; }
    }

    public class ReportSummary
    {
        public string ReportId { get; set; } = string.Empty;
        public string ReportType { get; set; } = string.Empty;
        public string Format { get; set; } = string.Empty;
        public DateTime GeneratedAt { get; set; }
        public string Status { get; set; } = string.Empty;
        public int RecordCount { get; set; }
        public string GeneratedBy { get; set; } = string.Empty;
    }
}
