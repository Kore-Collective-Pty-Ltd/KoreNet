using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;

namespace OmegaOmega.KoreNet.Infrastructure.Services.Integration
{
    public interface IKoreOpsClient
    {
        Task<KoreOpsDashboard> GetDashboardAsync(CancellationToken ct = default);
        Task<List<OperationalTask>> GetTasksAsync(TaskQuery query, CancellationToken ct = default);
        Task<OperationalTask> GetTaskAsync(string taskId, CancellationToken ct = default);
        Task<TaskResult> CreateTaskAsync(CreateTaskRequest request, CancellationToken ct = default);
        Task<TaskResult> UpdateTaskAsync(string taskId, UpdateTaskRequest request, CancellationToken ct = default);
        Task<TaskResult> AssignTaskAsync(string taskId, string assigneeId, CancellationToken ct = default);
        Task<TaskResult> CompleteTaskAsync(string taskId, TaskCompletionRequest request, CancellationToken ct = default);
        Task<List<OperationalQueue>> GetQueuesAsync(CancellationToken ct = default);
        Task<OperationalQueue> GetQueueAsync(string queueId, CancellationToken ct = default);
        Task<List<OperationalMetric>> GetMetricsAsync(OpsMetricsQuery query, CancellationToken ct = default);
        Task<List<OperationalReport>> GetReportsAsync(ReportQuery query, CancellationToken ct = default);
        Task<OperationalReport> GenerateReportAsync(GenerateReportRequest request, CancellationToken ct = default);
    }

    public class KoreOpsDashboard
    {
        public int TotalTasks { get; set; }
        public int PendingTasks { get; set; }
        public int InProgressTasks { get; set; }
        public int CompletedTasks { get; set; }
        public int OverdueTasks { get; set; }
        public List<OperationalTask> RecentTasks { get; set; } = new();
        public List<OperationalQueue> Queues { get; set; } = new();
        public OpsMetrics Metrics { get; set; } = new();
        public DateTime LastUpdated { get; set; }
    }

    public class OpsMetrics
    {
        public double AverageCompletionTime { get; set; }
        public double TaskCompletionRate { get; set; }
        public int TasksCompletedToday { get; set; }
        public int TasksCreatedToday { get; set; }
        public Dictionary<string, int> TasksByPriority { get; set; } = new();
        public Dictionary<string, int> TasksByStatus { get; set; } = new();
    }

    public class OperationalTask
    {
        public string TaskId { get; set; } = string.Empty;
        public string Title { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
        public string TaskType { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string Priority { get; set; } = string.Empty;
        public string QueueId { get; set; } = string.Empty;
        public string AssigneeId { get; set; } = string.Empty;
        public string AssigneeName { get; set; } = string.Empty;
        public string CreatedBy { get; set; } = string.Empty;
        public DateTime CreatedAt { get; set; }
        public DateTime? DueAt { get; set; }
        public DateTime? StartedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
        public List<TaskComment> Comments { get; set; } = new();
        public List<TaskAttachment> Attachments { get; set; } = new();
        public Dictionary<string, object> Metadata { get; set; } = new();
    }

    public class TaskComment
    {
        public string CommentId { get; set; } = string.Empty;
        public string AuthorId { get; set; } = string.Empty;
        public string AuthorName { get; set; } = string.Empty;
        public string Content { get; set; } = string.Empty;
        public DateTime CreatedAt { get; set; }
    }

    public class TaskAttachment
    {
        public string AttachmentId { get; set; } = string.Empty;
        public string FileName { get; set; } = string.Empty;
        public string FileType { get; set; } = string.Empty;
        public long FileSize { get; set; }
        public string Url { get; set; } = string.Empty;
        public DateTime UploadedAt { get; set; }
    }

    public class TaskQuery
    {
        public string? QueueId { get; set; }
        public string? Status { get; set; }
        public string? Priority { get; set; }
        public string? AssigneeId { get; set; }
        public string? TaskType { get; set; }
        public DateTime? DueBefore { get; set; }
        public DateTime? DueAfter { get; set; }
        public int PageSize { get; set; } = 50;
        public int PageNumber { get; set; } = 1;
    }

    public class CreateTaskRequest
    {
        public string Title { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
        public string TaskType { get; set; } = string.Empty;
        public string Priority { get; set; } = "medium";
        public string QueueId { get; set; } = string.Empty;
        public string? AssigneeId { get; set; }
        public DateTime? DueAt { get; set; }
        public Dictionary<string, object> Metadata { get; set; } = new();
    }

    public class UpdateTaskRequest
    {
        public string? Title { get; set; }
        public string? Description { get; set; }
        public string? Status { get; set; }
        public string? Priority { get; set; }
        public DateTime? DueAt { get; set; }
        public Dictionary<string, object>? Metadata { get; set; }
    }

    public class TaskCompletionRequest
    {
        public string Resolution { get; set; } = string.Empty;
        public string Notes { get; set; } = string.Empty;
    }

    public class TaskResult
    {
        public bool Success { get; set; }
        public string TaskId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class OperationalQueue
    {
        public string QueueId { get; set; } = string.Empty;
        public string Name { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
        public int TotalTasks { get; set; }
        public int PendingTasks { get; set; }
        public int InProgressTasks { get; set; }
        public List<string> AssignedTeams { get; set; } = new();
        public QueueConfig Config { get; set; } = new();
    }

    public class QueueConfig
    {
        public int MaxConcurrentTasks { get; set; }
        public TimeSpan DefaultSLA { get; set; }
        public bool AutoAssign { get; set; }
        public string EscalationPolicy { get; set; } = string.Empty;
    }

    public class OperationalMetric
    {
        public string MetricId { get; set; } = string.Empty;
        public string MetricName { get; set; } = string.Empty;
        public string MetricType { get; set; } = string.Empty;
        public double Value { get; set; }
        public string Unit { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
        public Dictionary<string, string> Dimensions { get; set; } = new();
    }

    public class OpsMetricsQuery
    {
        public string? MetricType { get; set; }
        public string? QueueId { get; set; }
        public DateTime StartTime { get; set; }
        public DateTime EndTime { get; set; }
        public string Aggregation { get; set; } = "avg";
        public TimeSpan Interval { get; set; } = TimeSpan.FromHours(1);
    }

    public class ReportQuery
    {
        public string? ReportType { get; set; }
        public DateTime? StartDate { get; set; }
        public DateTime? EndDate { get; set; }
        public int PageSize { get; set; } = 20;
        public int PageNumber { get; set; } = 1;
    }

    public class OperationalReport
    {
        public string ReportId { get; set; } = string.Empty;
        public string ReportType { get; set; } = string.Empty;
        public string Title { get; set; } = string.Empty;
        public DateTime GeneratedAt { get; set; }
        public DateTime PeriodStart { get; set; }
        public DateTime PeriodEnd { get; set; }
        public string Status { get; set; } = string.Empty;
        public string DownloadUrl { get; set; } = string.Empty;
        public Dictionary<string, object> Summary { get; set; } = new();
    }

    public class GenerateReportRequest
    {
        public string ReportType { get; set; } = string.Empty;
        public DateTime PeriodStart { get; set; }
        public DateTime PeriodEnd { get; set; }
        public string Format { get; set; } = "pdf";
        public Dictionary<string, object> Parameters { get; set; } = new();
    }
}
