using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;

namespace OmegaOmega.KoreNet.Infrastructure.Services.Integration
{
    public interface ICronjobsClient
    {
        Task<CronjobsDashboard> GetDashboardAsync(CancellationToken ct = default);
        Task<List<CronjobDefinition>> GetJobsAsync(CancellationToken ct = default);
        Task<CronjobDefinition> GetJobAsync(string jobId, CancellationToken ct = default);
        Task<CronjobResult> CreateJobAsync(CreateCronjobRequest request, CancellationToken ct = default);
        Task<CronjobResult> UpdateJobAsync(string jobId, UpdateCronjobRequest request, CancellationToken ct = default);
        Task<CronjobResult> DeleteJobAsync(string jobId, CancellationToken ct = default);
        Task<CronjobResult> EnableJobAsync(string jobId, CancellationToken ct = default);
        Task<CronjobResult> DisableJobAsync(string jobId, CancellationToken ct = default);
        Task<CronjobResult> TriggerJobAsync(string jobId, CancellationToken ct = default);
        Task<List<CronjobExecution>> GetExecutionHistoryAsync(ExecutionHistoryQuery query, CancellationToken ct = default);
        Task<CronjobExecution> GetExecutionAsync(string executionId, CancellationToken ct = default);
        Task<CronjobResult> CancelExecutionAsync(string executionId, CancellationToken ct = default);
        Task<List<CronjobSchedule>> GetUpcomingScheduleAsync(int hours = 24, CancellationToken ct = default);
    }

    public class CronjobsDashboard
    {
        public int TotalJobs { get; set; }
        public int ActiveJobs { get; set; }
        public int DisabledJobs { get; set; }
        public int ExecutionsToday { get; set; }
        public int SuccessfulExecutions { get; set; }
        public int FailedExecutions { get; set; }
        public double SuccessRate { get; set; }
        public List<CronjobDefinition> Jobs { get; set; } = new();
        public List<CronjobExecution> RecentExecutions { get; set; } = new();
        public List<CronjobSchedule> UpcomingSchedule { get; set; } = new();
        public CronjobMetrics Metrics { get; set; } = new();
        public DateTime LastUpdated { get; set; }
    }

    public class CronjobMetrics
    {
        public int TotalExecutionsThisWeek { get; set; }
        public double AverageExecutionTime { get; set; }
        public int LongestRunningJob { get; set; }
        public int MostFrequentJob { get; set; }
        public Dictionary<string, int> ExecutionsByJob { get; set; } = new();
        public Dictionary<string, int> FailuresByJob { get; set; } = new();
    }

    public class CronjobDefinition
    {
        public string JobId { get; set; } = string.Empty;
        public string Name { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
        public string CronExpression { get; set; } = string.Empty;
        public string JobType { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public bool IsEnabled { get; set; }
        public string Command { get; set; } = string.Empty;
        public Dictionary<string, object> Parameters { get; set; } = new();
        public CronjobConfig Config { get; set; } = new();
        public DateTime CreatedAt { get; set; }
        public DateTime? LastExecutedAt { get; set; }
        public DateTime? NextExecutionAt { get; set; }
        public string LastExecutionStatus { get; set; } = string.Empty;
    }

    public class CronjobConfig
    {
        public TimeSpan Timeout { get; set; }
        public int MaxRetries { get; set; }
        public TimeSpan RetryDelay { get; set; }
        public bool NotifyOnFailure { get; set; }
        public bool NotifyOnSuccess { get; set; }
        public List<string> NotificationRecipients { get; set; } = new();
        public bool AllowConcurrent { get; set; }
        public string Priority { get; set; } = "normal";
    }

    public class CreateCronjobRequest
    {
        public string Name { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
        public string CronExpression { get; set; } = string.Empty;
        public string JobType { get; set; } = string.Empty;
        public string Command { get; set; } = string.Empty;
        public Dictionary<string, object> Parameters { get; set; } = new();
        public CronjobConfig Config { get; set; } = new();
        public bool IsEnabled { get; set; } = true;
    }

    public class UpdateCronjobRequest
    {
        public string? Name { get; set; }
        public string? Description { get; set; }
        public string? CronExpression { get; set; }
        public string? Command { get; set; }
        public Dictionary<string, object>? Parameters { get; set; }
        public CronjobConfig? Config { get; set; }
    }

    public class CronjobResult
    {
        public bool Success { get; set; }
        public string JobId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string ExecutionId { get; set; } = string.Empty;
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class CronjobExecution
    {
        public string ExecutionId { get; set; } = string.Empty;
        public string JobId { get; set; } = string.Empty;
        public string JobName { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string TriggerType { get; set; } = string.Empty;
        public DateTime StartedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
        public TimeSpan Duration { get; set; }
        public string Output { get; set; } = string.Empty;
        public string ErrorOutput { get; set; } = string.Empty;
        public int ExitCode { get; set; }
        public int RetryCount { get; set; }
    }

    public class ExecutionHistoryQuery
    {
        public string? JobId { get; set; }
        public string? Status { get; set; }
        public DateTime? StartDate { get; set; }
        public DateTime? EndDate { get; set; }
        public int PageSize { get; set; } = 50;
        public int PageNumber { get; set; } = 1;
    }

    public class CronjobSchedule
    {
        public string JobId { get; set; } = string.Empty;
        public string JobName { get; set; } = string.Empty;
        public DateTime ScheduledAt { get; set; }
        public string CronExpression { get; set; } = string.Empty;
    }
}
