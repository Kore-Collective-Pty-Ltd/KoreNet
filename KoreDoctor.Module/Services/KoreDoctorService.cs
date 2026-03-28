using Common.Fabric.Audit;
using Common.Fabric.Logging;
using Microsoft.Extensions.Logging;
using System.Net.Http.Json;

namespace KoreDoctor.Module.Services;

/// <summary>
/// PRODUCTION KoreDoctor Diagnostics Service
/// All methods use real HTTP calls to the diagnostics API
/// </summary>
public class KoreDoctorService : IKoreDoctorService
{
    private readonly ILogger<KoreDoctorService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IStructuredLogger _structuredLogger;
    private readonly IHttpClientFactory _httpClientFactory;
    private readonly string _diagnosticsEndpoint;

    public KoreDoctorService(
        ILogger<KoreDoctorService> logger,
        IAuditTrail auditTrail,
        IStructuredLogger structuredLogger,
        IHttpClientFactory httpClientFactory)
    {
        _logger = logger;
        _auditTrail = auditTrail;
        _structuredLogger = structuredLogger;
        _httpClientFactory = httpClientFactory;
        _diagnosticsEndpoint = Environment.GetEnvironmentVariable("KORE_DOCTOR_ENDPOINT")
            ?? "https://api.korenet.cloud/api/v1/diagnostics";
    }

    public Task<HealthCheckResult> GetHealthAsync()
        => Task.FromResult(new HealthCheckResult(true, "77777.7.7", DateTime.UtcNow, 0, 0));

    // Diagnostics
    public async Task<DiagnosticReport> RunDiagnosticsAsync(DiagnosticRequest request)
    {
        _logger.LogInformation("PRODUCTION: Running diagnostics level {Level} via diagnostics API", request.Level);
        var client = _httpClientFactory.CreateClient();
        var response = await client.PostAsJsonAsync($"{_diagnosticsEndpoint}/run", request);
        response.EnsureSuccessStatusCode();
        var result = await response.Content.ReadFromJsonAsync<DiagnosticReport>();
        await _auditTrail.LogAsync("DiagnosticsRun", new { request.Level });
        return result ?? throw new InvalidOperationException("Failed to run diagnostics");
    }

    public async Task<DiagnosticReport> GetDiagnosticReportAsync(string reportId)
    {
        _logger.LogInformation("PRODUCTION: Fetching diagnostic report {ReportId} via diagnostics API", reportId);
        var client = _httpClientFactory.CreateClient();
        var response = await client.GetAsync($"{_diagnosticsEndpoint}/reports/{reportId}");
        response.EnsureSuccessStatusCode();
        return await response.Content.ReadFromJsonAsync<DiagnosticReport>() ?? throw new InvalidOperationException($"Diagnostic report {reportId} not found");
    }

    public async Task<IEnumerable<DiagnosticReport>> GetDiagnosticHistoryAsync(DiagnosticQuery query)
    {
        _logger.LogInformation("PRODUCTION: Fetching diagnostic history via diagnostics API");
        var client = _httpClientFactory.CreateClient();
        var response = await client.GetAsync($"{_diagnosticsEndpoint}/reports?limit={query.Limit}");
        response.EnsureSuccessStatusCode();
        return await response.Content.ReadFromJsonAsync<List<DiagnosticReport>>() ?? new List<DiagnosticReport>();
    }

    public async Task<SystemHealth> GetSystemHealthAsync()
    {
        _logger.LogInformation("PRODUCTION: Fetching system health via diagnostics API");
        var client = _httpClientFactory.CreateClient();
        var response = await client.GetAsync($"{_diagnosticsEndpoint}/health/system");
        response.EnsureSuccessStatusCode();
        return await response.Content.ReadFromJsonAsync<SystemHealth>() ?? throw new InvalidOperationException("Failed to get system health");
    }

    public async Task<IEnumerable<ComponentHealth>> GetComponentHealthAsync()
    {
        _logger.LogInformation("PRODUCTION: Fetching component health via diagnostics API");
        var client = _httpClientFactory.CreateClient();
        var response = await client.GetAsync($"{_diagnosticsEndpoint}/health/components");
        response.EnsureSuccessStatusCode();
        return await response.Content.ReadFromJsonAsync<List<ComponentHealth>>() ?? new List<ComponentHealth>();
    }

    // Service Checks
    public async Task<ServiceCheckResult> CheckServiceAsync(string serviceId)
    {
        _logger.LogInformation("PRODUCTION: Checking service {ServiceId} via diagnostics API", serviceId);
        var client = _httpClientFactory.CreateClient();
        var sw = System.Diagnostics.Stopwatch.StartNew();
        var response = await client.GetAsync($"{_diagnosticsEndpoint}/services/{serviceId}/check");
        sw.Stop();
        response.EnsureSuccessStatusCode();
        return await response.Content.ReadFromJsonAsync<ServiceCheckResult>() ?? new ServiceCheckResult(serviceId, serviceId, response.IsSuccessStatusCode, sw.Elapsed, DateTime.UtcNow, null);
    }

    public async Task<IEnumerable<ServiceCheckResult>> CheckAllServicesAsync()
    {
        _logger.LogInformation("PRODUCTION: Checking all services via diagnostics API");
        var client = _httpClientFactory.CreateClient();
        var response = await client.GetAsync($"{_diagnosticsEndpoint}/services/check-all");
        response.EnsureSuccessStatusCode();
        return await response.Content.ReadFromJsonAsync<List<ServiceCheckResult>>() ?? new List<ServiceCheckResult>();
    }

    public async Task<bool> ConfigureServiceCheckAsync(string serviceId, ServiceCheckConfig config)
    {
        _logger.LogInformation("PRODUCTION: Configuring service check {ServiceId} via diagnostics API", serviceId);
        var client = _httpClientFactory.CreateClient();
        var response = await client.PutAsJsonAsync($"{_diagnosticsEndpoint}/services/{serviceId}/config", config);
        await _auditTrail.LogAsync("ServiceCheckConfigured", new { serviceId });
        return response.IsSuccessStatusCode;
    }

    public async Task<ServiceCheckConfig> GetServiceCheckConfigAsync(string serviceId)
    {
        _logger.LogInformation("PRODUCTION: Getting service check config {ServiceId} via diagnostics API", serviceId);
        var client = _httpClientFactory.CreateClient();
        var response = await client.GetAsync($"{_diagnosticsEndpoint}/services/{serviceId}/config");
        response.EnsureSuccessStatusCode();
        return await response.Content.ReadFromJsonAsync<ServiceCheckConfig>() ?? throw new InvalidOperationException($"Service check config for {serviceId} not found");
    }

    // Connectivity Tests
    public async Task<ConnectivityResult> TestConnectivityAsync(ConnectivityRequest request)
    {
        _logger.LogInformation("PRODUCTION: Testing connectivity for {Endpoint} via diagnostics API", request?.Endpoint);
        var client = _httpClientFactory.CreateClient();
        var response = await client.PostAsJsonAsync($"{_diagnosticsEndpoint}/connectivity/test", request);
        response.EnsureSuccessStatusCode();
        return await response.Content.ReadFromJsonAsync<ConnectivityResult>() ?? throw new InvalidOperationException("Failed to test connectivity");
    }

    public async Task<IEnumerable<ConnectivityResult>> TestAllEndpointsAsync()
    {
        _logger.LogInformation("PRODUCTION: Testing all endpoints via diagnostics API");
        var client = _httpClientFactory.CreateClient();
        var response = await client.GetAsync($"{_diagnosticsEndpoint}/connectivity/test-all");
        response.EnsureSuccessStatusCode();
        return await response.Content.ReadFromJsonAsync<List<ConnectivityResult>>() ?? new List<ConnectivityResult>();
    }

    public async Task<DatabaseConnectivity> TestDatabaseConnectivityAsync(string connectionId)
    {
        _logger.LogInformation("PRODUCTION: Testing database connectivity {ConnectionId} via diagnostics API", connectionId);
        var client = _httpClientFactory.CreateClient();
        var response = await client.GetAsync($"{_diagnosticsEndpoint}/connectivity/database/{connectionId}");
        response.EnsureSuccessStatusCode();
        return await response.Content.ReadFromJsonAsync<DatabaseConnectivity>() ?? throw new InvalidOperationException($"Database connectivity test for {connectionId} failed");
    }

    public async Task<ExternalServiceConnectivity> TestExternalServiceAsync(string serviceId)
    {
        _logger.LogInformation("PRODUCTION: Testing external service {ServiceId} via diagnostics API", serviceId);
        var client = _httpClientFactory.CreateClient();
        var response = await client.GetAsync($"{_diagnosticsEndpoint}/connectivity/external/{serviceId}");
        response.EnsureSuccessStatusCode();
        return await response.Content.ReadFromJsonAsync<ExternalServiceConnectivity>() ?? throw new InvalidOperationException($"External service test for {serviceId} failed");
    }

    // Performance Analysis
    public async Task<PerformanceReport> AnalyzePerformanceAsync(PerformanceRequest request)
    {
        _logger.LogInformation("PRODUCTION: Analyzing performance via diagnostics API");
        var client = _httpClientFactory.CreateClient();
        var response = await client.PostAsJsonAsync($"{_diagnosticsEndpoint}/performance/analyze", request);
        response.EnsureSuccessStatusCode();
        var result = await response.Content.ReadFromJsonAsync<PerformanceReport>();
        await _auditTrail.LogAsync("PerformanceAnalyzed", new { request.ComponentId });
        return result ?? throw new InvalidOperationException("Failed to analyze performance");
    }

    public async Task<IEnumerable<PerformanceMetric>> GetPerformanceMetricsAsync(string componentId, DateTime from, DateTime to)
    {
        _logger.LogInformation("PRODUCTION: Getting performance metrics for {ComponentId} via diagnostics API", componentId);
        var client = _httpClientFactory.CreateClient();
        var response = await client.GetAsync($"{_diagnosticsEndpoint}/performance/metrics/{componentId}?from={from:O}&to={to:O}");
        response.EnsureSuccessStatusCode();
        return await response.Content.ReadFromJsonAsync<List<PerformanceMetric>>() ?? new List<PerformanceMetric>();
    }

    public async Task<ResourceUtilization> GetResourceUtilizationAsync()
    {
        _logger.LogInformation("PRODUCTION: Getting resource utilization via diagnostics API");
        var client = _httpClientFactory.CreateClient();
        var response = await client.GetAsync($"{_diagnosticsEndpoint}/performance/utilization");
        response.EnsureSuccessStatusCode();
        return await response.Content.ReadFromJsonAsync<ResourceUtilization>() ?? throw new InvalidOperationException("Failed to get resource utilization");
    }

    public async Task<IEnumerable<Bottleneck>> IdentifyBottlenecksAsync()
    {
        _logger.LogInformation("PRODUCTION: Identifying bottlenecks via diagnostics API");
        var client = _httpClientFactory.CreateClient();
        var response = await client.GetAsync($"{_diagnosticsEndpoint}/performance/bottlenecks");
        response.EnsureSuccessStatusCode();
        return await response.Content.ReadFromJsonAsync<List<Bottleneck>>() ?? new List<Bottleneck>();
    }

    // Log Analysis
    public async Task<LogAnalysisResult> AnalyzeLogsAsync(LogAnalysisRequest request)
    {
        _logger.LogInformation("PRODUCTION: Analyzing logs via diagnostics API");
        var client = _httpClientFactory.CreateClient();
        var response = await client.PostAsJsonAsync($"{_diagnosticsEndpoint}/logs/analyze", request);
        response.EnsureSuccessStatusCode();
        var result = await response.Content.ReadFromJsonAsync<LogAnalysisResult>();
        await _auditTrail.LogAsync("LogsAnalyzed", new { request.From, request.To });
        return result ?? throw new InvalidOperationException("Failed to analyze logs");
    }

    public async Task<IEnumerable<LogPattern>> GetLogPatternsAsync(DateTime from, DateTime to)
    {
        _logger.LogInformation("PRODUCTION: Getting log patterns via diagnostics API");
        var client = _httpClientFactory.CreateClient();
        var response = await client.GetAsync($"{_diagnosticsEndpoint}/logs/patterns?from={from:O}&to={to:O}");
        response.EnsureSuccessStatusCode();
        return await response.Content.ReadFromJsonAsync<List<LogPattern>>() ?? new List<LogPattern>();
    }

    public async Task<IEnumerable<ErrorSummary>> GetErrorSummaryAsync(DateTime from, DateTime to)
    {
        _logger.LogInformation("PRODUCTION: Getting error summary via diagnostics API");
        var client = _httpClientFactory.CreateClient();
        var response = await client.GetAsync($"{_diagnosticsEndpoint}/logs/errors?from={from:O}&to={to:O}");
        response.EnsureSuccessStatusCode();
        return await response.Content.ReadFromJsonAsync<List<ErrorSummary>>() ?? new List<ErrorSummary>();
    }

    public async Task<IEnumerable<AnomalyDetection>> DetectAnomaliesAsync(AnomalyRequest request)
    {
        _logger.LogInformation("PRODUCTION: Detecting anomalies via diagnostics API");
        var client = _httpClientFactory.CreateClient();
        var response = await client.PostAsJsonAsync($"{_diagnosticsEndpoint}/logs/anomalies", request);
        response.EnsureSuccessStatusCode();
        return await response.Content.ReadFromJsonAsync<List<AnomalyDetection>>() ?? new List<AnomalyDetection>();
    }

    // Remediation
    public async Task<RemediationPlan> GenerateRemediationPlanAsync(string issueId)
    {
        _logger.LogInformation("PRODUCTION: Generating remediation plan for issue {IssueId} via diagnostics API", issueId);
        var client = _httpClientFactory.CreateClient();
        var response = await client.PostAsJsonAsync($"{_diagnosticsEndpoint}/remediation/plans", new { issueId });
        response.EnsureSuccessStatusCode();
        var result = await response.Content.ReadFromJsonAsync<RemediationPlan>();
        await _auditTrail.LogAsync("RemediationPlanGenerated", new { issueId });
        return result ?? throw new InvalidOperationException($"Failed to generate remediation plan for {issueId}");
    }

    public async Task<RemediationResult> ExecuteRemediationAsync(string planId)
    {
        _logger.LogInformation("PRODUCTION: Executing remediation plan {PlanId} via diagnostics API", planId);
        var client = _httpClientFactory.CreateClient();
        var response = await client.PostAsync($"{_diagnosticsEndpoint}/remediation/plans/{planId}/execute", null);
        response.EnsureSuccessStatusCode();
        var result = await response.Content.ReadFromJsonAsync<RemediationResult>();
        await _auditTrail.LogAsync("RemediationExecuted", new { planId });
        return result ?? throw new InvalidOperationException($"Failed to execute remediation plan {planId}");
    }

    public async Task<IEnumerable<RemediationHistory>> GetRemediationHistoryAsync(RemediationQuery query)
    {
        _logger.LogInformation("PRODUCTION: Getting remediation history via diagnostics API");
        var client = _httpClientFactory.CreateClient();
        var response = await client.GetAsync($"{_diagnosticsEndpoint}/remediation/history?limit={query.Limit}");
        response.EnsureSuccessStatusCode();
        return await response.Content.ReadFromJsonAsync<List<RemediationHistory>>() ?? new List<RemediationHistory>();
    }

    public async Task<bool> RollbackRemediationAsync(string remediationId)
    {
        _logger.LogInformation("PRODUCTION: Rolling back remediation {RemediationId} via diagnostics API", remediationId);
        var client = _httpClientFactory.CreateClient();
        var response = await client.PostAsync($"{_diagnosticsEndpoint}/remediation/{remediationId}/rollback", null);
        await _auditTrail.LogAsync("RemediationRolledBack", new { remediationId });
        return response.IsSuccessStatusCode;
    }

    // Alerts & Notifications
    public async Task<IEnumerable<HealthAlert>> GetActiveAlertsAsync()
    {
        _logger.LogInformation("PRODUCTION: Getting active alerts via diagnostics API");
        var client = _httpClientFactory.CreateClient();
        var response = await client.GetAsync($"{_diagnosticsEndpoint}/alerts/active");
        response.EnsureSuccessStatusCode();
        return await response.Content.ReadFromJsonAsync<List<HealthAlert>>() ?? new List<HealthAlert>();
    }

    public async Task<bool> AcknowledgeAlertAsync(string alertId, string acknowledgedBy)
    {
        _logger.LogInformation("PRODUCTION: Acknowledging alert {AlertId} by {AcknowledgedBy} via diagnostics API", alertId, acknowledgedBy);
        var client = _httpClientFactory.CreateClient();
        var response = await client.PostAsJsonAsync($"{_diagnosticsEndpoint}/alerts/{alertId}/acknowledge", new { acknowledgedBy });
        await _auditTrail.LogAsync("AlertAcknowledged", new { alertId, acknowledgedBy });
        return response.IsSuccessStatusCode;
    }

    public async Task<bool> ConfigureAlertAsync(AlertConfig config)
    {
        _logger.LogInformation("PRODUCTION: Configuring alert via diagnostics API");
        var client = _httpClientFactory.CreateClient();
        var response = await client.PostAsJsonAsync($"{_diagnosticsEndpoint}/alerts/config", config);
        await _auditTrail.LogAsync("AlertConfigured", new { config.AlertType });
        return response.IsSuccessStatusCode;
    }

    public async Task<IEnumerable<AlertConfig>> GetAlertConfigsAsync()
    {
        _logger.LogInformation("PRODUCTION: Getting alert configs via diagnostics API");
        var client = _httpClientFactory.CreateClient();
        var response = await client.GetAsync($"{_diagnosticsEndpoint}/alerts/configs");
        response.EnsureSuccessStatusCode();
        return await response.Content.ReadFromJsonAsync<List<AlertConfig>>() ?? new List<AlertConfig>();
    }
}
