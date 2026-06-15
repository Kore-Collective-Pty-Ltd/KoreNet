using System;
using System.Collections.Generic;
using System.Net.Http;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;
using KoreNet.Config.Options;

namespace OmegaOmega.KoreNet.Infrastructure.Services.Integration
{
    public class KoreOpsClient : BaseKoreNetClient, IKoreOpsClient
    {
        public KoreOpsClient(
            HttpClient httpClient,
            ILogger<KoreOpsClient> logger,
            IOptions<KoreNetOptions> options) : base(httpClient, logger, options)
        {
        }

        public async Task<KoreOpsDashboard> GetDashboardAsync(CancellationToken ct = default)
        {
            Logger.LogInformation("Getting KoreOps dashboard");
            var result = await GetAsync<KoreOpsDashboard>("/ops/dashboard", ct);
            return result ?? new KoreOpsDashboard { LastUpdated = DateTime.UtcNow };
        }

        public async Task<List<OperationalTask>> GetTasksAsync(TaskQuery query, CancellationToken ct = default)
        {
            Logger.LogInformation("Getting operational tasks");
            var queryParams = new List<string>();
            if (!string.IsNullOrEmpty(query.QueueId)) queryParams.Add($"queueId={query.QueueId}");
            if (!string.IsNullOrEmpty(query.Status)) queryParams.Add($"status={query.Status}");
            if (!string.IsNullOrEmpty(query.Priority)) queryParams.Add($"priority={query.Priority}");
            if (!string.IsNullOrEmpty(query.AssigneeId)) queryParams.Add($"assigneeId={query.AssigneeId}");
            if (!string.IsNullOrEmpty(query.TaskType)) queryParams.Add($"taskType={query.TaskType}");
            queryParams.Add($"pageSize={query.PageSize}");
            queryParams.Add($"pageNumber={query.PageNumber}");
            
            var queryString = queryParams.Count > 0 ? "?" + string.Join("&", queryParams) : "";
            var result = await GetAsync<List<OperationalTask>>($"/ops/tasks{queryString}", ct);
            return result ?? new List<OperationalTask>();
        }

        public async Task<OperationalTask> GetTaskAsync(string taskId, CancellationToken ct = default)
        {
            Logger.LogInformation("Getting task {TaskId}", taskId);
            var result = await GetAsync<OperationalTask>($"/ops/tasks/{taskId}", ct);
            return result ?? new OperationalTask { TaskId = taskId, Status = "UNKNOWN" };
        }

        public async Task<TaskResult> CreateTaskAsync(CreateTaskRequest request, CancellationToken ct = default)
        {
            Logger.LogInformation("Creating task {Title}", request.Title);
            var result = await PostAsync<CreateTaskRequest, TaskResult>("/ops/tasks", request, ct);
            return result ?? new TaskResult { Success = false, ErrorMessage = "Failed to create task" };
        }

        public async Task<TaskResult> UpdateTaskAsync(string taskId, UpdateTaskRequest request, CancellationToken ct = default)
        {
            Logger.LogInformation("Updating task {TaskId}", taskId);
            var result = await PutAsync<UpdateTaskRequest, TaskResult>($"/ops/tasks/{taskId}", request, ct);
            return result ?? new TaskResult { Success = false, TaskId = taskId, ErrorMessage = "Failed to update task" };
        }

        public async Task<TaskResult> AssignTaskAsync(string taskId, string assigneeId, CancellationToken ct = default)
        {
            Logger.LogInformation("Assigning task {TaskId} to {AssigneeId}", taskId, assigneeId);
            var result = await PostAsync<object, TaskResult>($"/ops/tasks/{taskId}/assign", new { assigneeId }, ct);
            return result ?? new TaskResult { Success = false, TaskId = taskId, ErrorMessage = "Failed to assign task" };
        }

        public async Task<TaskResult> CompleteTaskAsync(string taskId, TaskCompletionRequest request, CancellationToken ct = default)
        {
            Logger.LogInformation("Completing task {TaskId}", taskId);
            var result = await PostAsync<TaskCompletionRequest, TaskResult>($"/ops/tasks/{taskId}/complete", request, ct);
            return result ?? new TaskResult { Success = false, TaskId = taskId, ErrorMessage = "Failed to complete task" };
        }

        public async Task<List<OperationalQueue>> GetQueuesAsync(CancellationToken ct = default)
        {
            Logger.LogInformation("Getting operational queues");
            var result = await GetAsync<List<OperationalQueue>>("/ops/queues", ct);
            return result ?? new List<OperationalQueue>();
        }

        public async Task<OperationalQueue> GetQueueAsync(string queueId, CancellationToken ct = default)
        {
            Logger.LogInformation("Getting queue {QueueId}", queueId);
            var result = await GetAsync<OperationalQueue>($"/ops/queues/{queueId}", ct);
            return result ?? new OperationalQueue { QueueId = queueId };
        }

        public async Task<List<OperationalMetric>> GetMetricsAsync(OpsMetricsQuery query, CancellationToken ct = default)
        {
            Logger.LogInformation("Getting operational metrics");
            var queryParams = new List<string>();
            if (!string.IsNullOrEmpty(query.MetricType)) queryParams.Add($"metricType={query.MetricType}");
            if (!string.IsNullOrEmpty(query.QueueId)) queryParams.Add($"queueId={query.QueueId}");
            queryParams.Add($"startTime={query.StartTime:O}");
            queryParams.Add($"endTime={query.EndTime:O}");
            queryParams.Add($"aggregation={query.Aggregation}");
            
            var queryString = queryParams.Count > 0 ? "?" + string.Join("&", queryParams) : "";
            var result = await GetAsync<List<OperationalMetric>>($"/ops/metrics{queryString}", ct);
            return result ?? new List<OperationalMetric>();
        }

        public async Task<List<OperationalReport>> GetReportsAsync(ReportQuery query, CancellationToken ct = default)
        {
            Logger.LogInformation("Getting operational reports");
            var queryParams = new List<string>();
            if (!string.IsNullOrEmpty(query.ReportType)) queryParams.Add($"reportType={query.ReportType}");
            queryParams.Add($"pageSize={query.PageSize}");
            queryParams.Add($"pageNumber={query.PageNumber}");
            
            var queryString = queryParams.Count > 0 ? "?" + string.Join("&", queryParams) : "";
            var result = await GetAsync<List<OperationalReport>>($"/ops/reports{queryString}", ct);
            return result ?? new List<OperationalReport>();
        }

        public async Task<OperationalReport> GenerateReportAsync(GenerateReportRequest request, CancellationToken ct = default)
        {
            Logger.LogInformation("Generating report {ReportType}", request.ReportType);
            var result = await PostAsync<GenerateReportRequest, OperationalReport>("/ops/reports/generate", request, ct);
            return result ?? new OperationalReport { ReportType = request.ReportType, Status = "FAILED" };
        }
    }
}
