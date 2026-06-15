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
    public class CronjobsClient : BaseKoreNetClient, ICronjobsClient
    {
        public CronjobsClient(
            HttpClient httpClient,
            ILogger<CronjobsClient> logger,
            IOptions<KoreNetOptions> options) : base(httpClient, logger, options)
        {
        }

        public async Task<CronjobsDashboard> GetDashboardAsync(CancellationToken ct = default)
        {
            Logger.LogInformation("Getting Cronjobs dashboard");
            var result = await GetAsync<CronjobsDashboard>("/cronjobs/dashboard", ct);
            return result ?? new CronjobsDashboard { LastUpdated = DateTime.UtcNow };
        }

        public async Task<List<CronjobDefinition>> GetJobsAsync(CancellationToken ct = default)
        {
            Logger.LogInformation("Getting cronjobs");
            var result = await GetAsync<List<CronjobDefinition>>("/cronjobs", ct);
            return result ?? new List<CronjobDefinition>();
        }

        public async Task<CronjobDefinition> GetJobAsync(string jobId, CancellationToken ct = default)
        {
            Logger.LogInformation("Getting cronjob {JobId}", jobId);
            var result = await GetAsync<CronjobDefinition>($"/cronjobs/{jobId}", ct);
            return result ?? new CronjobDefinition { JobId = jobId, Status = "UNKNOWN" };
        }

        public async Task<CronjobResult> CreateJobAsync(CreateCronjobRequest request, CancellationToken ct = default)
        {
            Logger.LogInformation("Creating cronjob {Name}", request.Name);
            var result = await PostAsync<CreateCronjobRequest, CronjobResult>("/cronjobs", request, ct);
            return result ?? new CronjobResult { Success = false, ErrorMessage = "Failed to create job" };
        }

        public async Task<CronjobResult> UpdateJobAsync(string jobId, UpdateCronjobRequest request, CancellationToken ct = default)
        {
            Logger.LogInformation("Updating cronjob {JobId}", jobId);
            var result = await PutAsync<UpdateCronjobRequest, CronjobResult>($"/cronjobs/{jobId}", request, ct);
            return result ?? new CronjobResult { Success = false, JobId = jobId, ErrorMessage = "Failed to update job" };
        }

        public async Task<CronjobResult> DeleteJobAsync(string jobId, CancellationToken ct = default)
        {
            Logger.LogInformation("Deleting cronjob {JobId}", jobId);
            var result = await DeleteAsync<CronjobResult>($"/cronjobs/{jobId}", ct);
            return result ?? new CronjobResult { Success = false, JobId = jobId, ErrorMessage = "Failed to delete job" };
        }

        public async Task<CronjobResult> EnableJobAsync(string jobId, CancellationToken ct = default)
        {
            Logger.LogInformation("Enabling cronjob {JobId}", jobId);
            var result = await PostAsync<object, CronjobResult>($"/cronjobs/{jobId}/enable", new { }, ct);
            return result ?? new CronjobResult { Success = false, JobId = jobId, ErrorMessage = "Failed to enable job" };
        }

        public async Task<CronjobResult> DisableJobAsync(string jobId, CancellationToken ct = default)
        {
            Logger.LogInformation("Disabling cronjob {JobId}", jobId);
            var result = await PostAsync<object, CronjobResult>($"/cronjobs/{jobId}/disable", new { }, ct);
            return result ?? new CronjobResult { Success = false, JobId = jobId, ErrorMessage = "Failed to disable job" };
        }

        public async Task<CronjobResult> TriggerJobAsync(string jobId, CancellationToken ct = default)
        {
            Logger.LogInformation("Triggering cronjob {JobId}", jobId);
            var result = await PostAsync<object, CronjobResult>($"/cronjobs/{jobId}/trigger", new { }, ct);
            return result ?? new CronjobResult { Success = false, JobId = jobId, ErrorMessage = "Failed to trigger job" };
        }

        public async Task<List<CronjobExecution>> GetExecutionHistoryAsync(ExecutionHistoryQuery query, CancellationToken ct = default)
        {
            Logger.LogInformation("Getting execution history");
            var queryParams = new List<string>();
            if (!string.IsNullOrEmpty(query.JobId)) queryParams.Add($"jobId={query.JobId}");
            if (!string.IsNullOrEmpty(query.Status)) queryParams.Add($"status={query.Status}");
            queryParams.Add($"pageSize={query.PageSize}");
            queryParams.Add($"pageNumber={query.PageNumber}");
            
            var queryString = queryParams.Count > 0 ? "?" + string.Join("&", queryParams) : "";
            var result = await GetAsync<List<CronjobExecution>>($"/cronjobs/executions{queryString}", ct);
            return result ?? new List<CronjobExecution>();
        }

        public async Task<CronjobExecution> GetExecutionAsync(string executionId, CancellationToken ct = default)
        {
            Logger.LogInformation("Getting execution {ExecutionId}", executionId);
            var result = await GetAsync<CronjobExecution>($"/cronjobs/executions/{executionId}", ct);
            return result ?? new CronjobExecution { ExecutionId = executionId, Status = "UNKNOWN" };
        }

        public async Task<CronjobResult> CancelExecutionAsync(string executionId, CancellationToken ct = default)
        {
            Logger.LogInformation("Cancelling execution {ExecutionId}", executionId);
            var result = await PostAsync<object, CronjobResult>($"/cronjobs/executions/{executionId}/cancel", new { }, ct);
            return result ?? new CronjobResult { Success = false, ExecutionId = executionId, ErrorMessage = "Failed to cancel execution" };
        }

        public async Task<List<CronjobSchedule>> GetUpcomingScheduleAsync(int hours = 24, CancellationToken ct = default)
        {
            Logger.LogInformation("Getting upcoming schedule for next {Hours} hours", hours);
            var result = await GetAsync<List<CronjobSchedule>>($"/cronjobs/schedule?hours={hours}", ct);
            return result ?? new List<CronjobSchedule>();
        }
    }
}
