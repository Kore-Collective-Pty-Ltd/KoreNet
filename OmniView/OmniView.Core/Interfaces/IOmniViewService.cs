using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using OmniView.Core.Models;

namespace OmniView.Core.Interfaces
{
    public interface IOmniViewVisibilityJob
    {
        Task<OmniViewReport> ExecuteAsync(
            DateTime dateFrom,
            DateTime dateTo,
            List<string>? accountFilter = null,
            CancellationToken ct = default);
        
        Task<JobStatus> GetStatusAsync(
            string jobRunId,
            CancellationToken ct = default);
        
        Task<bool> CancelAsync(
            string jobRunId,
            CancellationToken ct = default);
    }

    public interface IOmniViewVisibilityService
    {
        Task StartAsync(CancellationToken ct = default);
        Task StopAsync(CancellationToken ct = default);
        
        Task<ServiceStatus> GetStatusAsync(CancellationToken ct = default);
        
        Task ProcessTransactionAsync(
            TransactionUnified transaction,
            CancellationToken ct = default);
        
        Task<VisibilityEnforcementResult> EnforceVisibilityAsync(
            string transactionId,
            VisibilityState targetState,
            CancellationToken ct = default);
        
        Task<AnchorResult> AnchorTransactionAsync(
            string transactionId,
            CancellationToken ct = default);
        
        Task SubscribeToSourcesAsync(CancellationToken ct = default);
    }

    public interface IOmniViewReportGenerator
    {
        Task<string> GenerateAccountReportPdfAsync(
            AccountReport accountReport,
            string outputPath,
            CancellationToken ct = default);
        
        Task<string> GenerateMasterReportPdfAsync(
            OmniViewReport report,
            string outputPath,
            CancellationToken ct = default);
        
        Task<string> ExportToCsvAsync(
            OmniViewReport report,
            string outputPath,
            CancellationToken ct = default);
        
        Task<string> ExportToJsonAsync(
            OmniViewReport report,
            string outputPath,
            CancellationToken ct = default);
    }

        public class JobStatus
        {
            public string JobId { get; set; } = string.Empty;
            public string JobRunId { get; set; } = string.Empty;
            public string JobName { get; set; } = "OmniViewUniversalVisibility";
            public JobState State { get; set; }
        
            public DateTime StartedAt { get; set; }
            public DateTime? CompletedAt { get; set; }
            public TimeSpan? Duration { get; set; }
        
            public int TotalSteps { get; set; }
            public int CompletedSteps { get; set; }
            public string CurrentStep { get; set; } = string.Empty;
            public double ProgressPercent { get; set; }
            public int Progress { get; set; }
            public string StatusMessage { get; set; } = string.Empty;
        
            public int TransactionsProcessed { get; set; }
            public int TransactionsTotal { get; set; }
            public int ErrorsEncountered { get; set; }
        
            public List<JobStepStatus> StepStatuses { get; set; } = new();
            public string? ErrorMessage { get; set; }
        }

        public enum JobState
        {
            Pending,
            Running,
            Completed,
            Failed,
            Cancelled,
            Cancelling
        }

    public class JobStepStatus
    {
        public string StepName { get; set; } = string.Empty;
        public JobState State { get; set; }
        public DateTime? StartedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
        public string? ErrorMessage { get; set; }
        public Dictionary<string, object> Metrics { get; set; } = new();
    }

    public class ServiceStatus
    {
        public string ServiceName { get; set; } = "OmniViewVisibilityService";
        public ServiceState State { get; set; }
        
        public DateTime StartedAt { get; set; }
        public TimeSpan Uptime { get; set; }
        
        public int ActiveSubscriptions { get; set; }
        public int TransactionsProcessedToday { get; set; }
        public int TransactionsProcessedTotal { get; set; }
        
        public int PendingTransactions { get; set; }
        public int ErrorsToday { get; set; }
        
        public double AverageProcessingTimeMs { get; set; }
        public double SuccessRate { get; set; }
        
        public List<SourceSubscriptionStatus> SourceSubscriptions { get; set; } = new();
        public HealthStatus Health { get; set; } = new();
    }

    public enum ServiceState
    {
        Stopped,
        Starting,
        Running,
        Stopping,
        Degraded,
        Failed
    }

    public class SourceSubscriptionStatus
    {
        public string SourceName { get; set; } = string.Empty;
        public string SourceType { get; set; } = string.Empty;
        public bool IsConnected { get; set; }
        public DateTime? LastMessageAt { get; set; }
        public int MessagesReceivedToday { get; set; }
        public int ErrorsToday { get; set; }
    }

    public class HealthStatus
    {
        public string OverallHealth { get; set; } = "HEALTHY";
        public Dictionary<string, ComponentHealthStatus> Components { get; set; } = new();
    }

    public class ComponentHealthStatus
    {
        public string ComponentName { get; set; } = string.Empty;
        public string Status { get; set; } = "HEALTHY";
        public DateTime LastChecked { get; set; } = DateTime.UtcNow;
        public string? ErrorMessage { get; set; }
    }
}
