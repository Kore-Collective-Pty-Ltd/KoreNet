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
    public class KorePulseClient : BaseKoreNetClient, IKorePulseClient
    {
        public KorePulseClient(
            HttpClient httpClient,
            ILogger<KorePulseClient> logger,
            IOptions<KoreNetOptions> options) : base(httpClient, logger, options)
        {
        }

        public async Task<PulseHealthDashboard> GetHealthDashboardAsync(CancellationToken ct = default)
        {
            Logger.LogInformation("Getting KorePulse health dashboard");
            var result = await GetAsync<PulseHealthDashboard>("/pulse/dashboard", ct);
            return result ?? new PulseHealthDashboard { OverallHealth = "UNKNOWN", LastUpdated = DateTime.UtcNow };
        }

        public async Task<List<ServiceHealth>> GetAllServicesHealthAsync(CancellationToken ct = default)
        {
            Logger.LogInformation("Getting all services health");
            var result = await GetAsync<List<ServiceHealth>>("/pulse/services", ct);
            return result ?? new List<ServiceHealth>();
        }

        public async Task<ServiceHealth> GetServiceHealthAsync(string serviceName, CancellationToken ct = default)
        {
            Logger.LogInformation("Getting service health for {ServiceName}", serviceName);
            var result = await GetAsync<ServiceHealth>($"/pulse/services/{serviceName}", ct);
            return result ?? new ServiceHealth { ServiceName = serviceName, Status = "UNKNOWN" };
        }

        public async Task<List<PulseAlert>> GetActiveAlertsAsync(CancellationToken ct = default)
        {
            Logger.LogInformation("Getting active alerts");
            var result = await GetAsync<List<PulseAlert>>("/pulse/alerts?status=active", ct);
            return result ?? new List<PulseAlert>();
        }

        public async Task<PulseAlertResult> AcknowledgeAlertAsync(string alertId, CancellationToken ct = default)
        {
            Logger.LogInformation("Acknowledging alert {AlertId}", alertId);
            var result = await PostAsync<object, PulseAlertResult>($"/pulse/alerts/{alertId}/acknowledge", new { }, ct);
            return result ?? new PulseAlertResult { Success = false, AlertId = alertId, ErrorMessage = "Failed to acknowledge alert" };
        }

        public async Task<PulseAlertResult> ResolveAlertAsync(string alertId, string resolution, CancellationToken ct = default)
        {
            Logger.LogInformation("Resolving alert {AlertId}", alertId);
            var result = await PostAsync<object, PulseAlertResult>($"/pulse/alerts/{alertId}/resolve", new { resolution }, ct);
            return result ?? new PulseAlertResult { Success = false, AlertId = alertId, ErrorMessage = "Failed to resolve alert" };
        }

        public async Task<List<PulseMetric>> GetMetricsAsync(PulseMetricsQuery query, CancellationToken ct = default)
        {
            Logger.LogInformation("Getting metrics for {ServiceName}", query.ServiceName);
            var queryString = $"?serviceName={query.ServiceName}&metricType={query.MetricType}&startTime={query.StartTime:O}&endTime={query.EndTime:O}";
            var result = await GetAsync<List<PulseMetric>>($"/pulse/metrics{queryString}", ct);
            return result ?? new List<PulseMetric>();
        }

        public async Task<HeartbeatResult> SendHeartbeatAsync(HeartbeatRequest request, CancellationToken ct = default)
        {
            Logger.LogInformation("Sending heartbeat for {ServiceName}", request.ServiceName);
            var result = await PostAsync<HeartbeatRequest, HeartbeatResult>("/pulse/heartbeat", request, ct);
            return result ?? new HeartbeatResult { Success = false, ErrorMessage = "Failed to send heartbeat" };
        }

        public async Task<List<IncidentReport>> GetIncidentsAsync(IncidentQuery query, CancellationToken ct = default)
        {
            Logger.LogInformation("Getting incidents");
            var queryParams = new List<string>();
            if (!string.IsNullOrEmpty(query.ServiceName)) queryParams.Add($"serviceName={query.ServiceName}");
            if (!string.IsNullOrEmpty(query.Severity)) queryParams.Add($"severity={query.Severity}");
            if (!string.IsNullOrEmpty(query.Status)) queryParams.Add($"status={query.Status}");
            queryParams.Add($"pageSize={query.PageSize}");
            queryParams.Add($"pageNumber={query.PageNumber}");
            
            var queryString = queryParams.Count > 0 ? "?" + string.Join("&", queryParams) : "";
            var result = await GetAsync<List<IncidentReport>>($"/pulse/incidents{queryString}", ct);
            return result ?? new List<IncidentReport>();
        }

        public async Task<IncidentReport> CreateIncidentAsync(CreateIncidentRequest request, CancellationToken ct = default)
        {
            Logger.LogInformation("Creating incident for {ServiceName}", request.ServiceName);
            var result = await PostAsync<CreateIncidentRequest, IncidentReport>("/pulse/incidents", request, ct);
            return result ?? new IncidentReport { Title = request.Title, Status = "FAILED" };
        }
    }
}
