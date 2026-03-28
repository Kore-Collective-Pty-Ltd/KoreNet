using Common.Fabric.Audit;
using Common.Fabric.Logging;
using Microsoft.Extensions.Logging;
using System.Net.Http.Json;
using System.Text.Json;

namespace KoreRouter.Module.Services;

public class KoreRouterService : IKoreRouterService
{
    private readonly ILogger<KoreRouterService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IStructuredLogger _structuredLogger;
    private readonly HttpClient _httpClient;
    private readonly string _fabricDataUrl;

    public KoreRouterService(
        ILogger<KoreRouterService> logger,
        IAuditTrail auditTrail,
        IStructuredLogger structuredLogger,
        IHttpClientFactory httpClientFactory)
    {
        _logger = logger;
        _auditTrail = auditTrail;
        _structuredLogger = structuredLogger;
        _httpClient = httpClientFactory.CreateClient("FabricData");
        _fabricDataUrl = Environment.GetEnvironmentVariable("FABRIC_DATA_API_URL")
            ?? "http://fabric-data.korenet.svc.cluster.local:5000";
    }

    public Task<HealthCheckResult> GetHealthAsync()
        => Task.FromResult(new HealthCheckResult(true, "77777.7.7", DateTime.UtcNow, 0, 0));

    public async Task<Route> CreateRouteAsync(CreateRouteRequest request)
    {
        _logger.LogInformation("Creating route: {RouteName} path={Path}", request.Name, request.Path);
        await _auditTrail.LogAsync("Router.CreateRoute", new { request.Name, request.Path, timestamp = DateTime.UtcNow });

        var response = await _httpClient.PostAsJsonAsync($"{_fabricDataUrl}/api/routes", new
        {
            name = request.Name,
            path = request.Path,
            methods = request.Methods,
            targetService = request.TargetService,
            priority = request.Priority,
            enabled = true,
            createdAt = DateTime.UtcNow
        });
        response.EnsureSuccessStatusCode();
        var route = await response.Content.ReadFromJsonAsync<Route>();
        _logger.LogInformation("Route created: {RouteId}", route?.RouteId);
        return route!;
    }

    public async Task<Route> GetRouteAsync(string routeId)
    {
        _logger.LogInformation("Getting route: {RouteId}", routeId);
        var response = await _httpClient.GetAsync($"{_fabricDataUrl}/api/routes/{Uri.EscapeDataString(routeId)}");
        response.EnsureSuccessStatusCode();
        var route = await response.Content.ReadFromJsonAsync<Route>();
        return route!;
    }

    public async Task<IEnumerable<Route>> ListRoutesAsync(RouteQuery query)
    {
        _logger.LogInformation("Listing routes with query");
        var response = await _httpClient.GetAsync($"{_fabricDataUrl}/api/routes?enabled={query.IsEnabled}&pathContains={Uri.EscapeDataString(query.PathContains ?? "")}&limit={query.Limit}");
        response.EnsureSuccessStatusCode();
        var routes = await response.Content.ReadFromJsonAsync<List<Route>>();
        return routes ?? new List<Route>();
    }

    public async Task<bool> UpdateRouteAsync(string routeId, RouteUpdate update)
    {
        _logger.LogInformation("Updating route: {RouteId}", routeId);
        await _auditTrail.LogAsync("Router.UpdateRoute", new { routeId, timestamp = DateTime.UtcNow });
        var response = await _httpClient.PutAsJsonAsync($"{_fabricDataUrl}/api/routes/{Uri.EscapeDataString(routeId)}", update);
        response.EnsureSuccessStatusCode();
        return true;
    }

    public async Task<bool> DeleteRouteAsync(string routeId)
    {
        _logger.LogInformation("Deleting route: {RouteId}", routeId);
        await _auditTrail.LogAsync("Router.DeleteRoute", new { routeId, timestamp = DateTime.UtcNow });
        var response = await _httpClient.DeleteAsync($"{_fabricDataUrl}/api/routes/{Uri.EscapeDataString(routeId)}");
        response.EnsureSuccessStatusCode();
        return true;
    }

    public async Task<bool> EnableRouteAsync(string routeId)
    {
        _logger.LogInformation("Enabling route: {RouteId}", routeId);
        await _auditTrail.LogAsync("Router.EnableRoute", new { routeId, timestamp = DateTime.UtcNow });
        var response = await _httpClient.PostAsync($"{_fabricDataUrl}/api/routes/{Uri.EscapeDataString(routeId)}/enable", null);
        response.EnsureSuccessStatusCode();
        return true;
    }

    public async Task<bool> DisableRouteAsync(string routeId)
    {
        _logger.LogInformation("Disabling route: {RouteId}", routeId);
        await _auditTrail.LogAsync("Router.DisableRoute", new { routeId, timestamp = DateTime.UtcNow });
        var response = await _httpClient.PostAsync($"{_fabricDataUrl}/api/routes/{Uri.EscapeDataString(routeId)}/disable", null);
        response.EnsureSuccessStatusCode();
        return true;
    }

    public async Task<RoutingRule> CreateRuleAsync(CreateRuleRequest request)
    {
        _logger.LogInformation("Creating rule for route: {RouteId}", request.RouteId);
        await _auditTrail.LogAsync("Router.CreateRule", new { request.RouteId, request.Name, timestamp = DateTime.UtcNow });
        var response = await _httpClient.PostAsJsonAsync($"{_fabricDataUrl}/api/routes/{Uri.EscapeDataString(request.RouteId)}/rules", request);
        response.EnsureSuccessStatusCode();
        var rule = await response.Content.ReadFromJsonAsync<RoutingRule>();
        return rule!;
    }

    public async Task<RoutingRule> GetRuleAsync(string ruleId)
    {
        _logger.LogInformation("Getting rule: {RuleId}", ruleId);
        var response = await _httpClient.GetAsync($"{_fabricDataUrl}/api/rules/{Uri.EscapeDataString(ruleId)}");
        response.EnsureSuccessStatusCode();
        var rule = await response.Content.ReadFromJsonAsync<RoutingRule>();
        return rule!;
    }

    public async Task<IEnumerable<RoutingRule>> ListRulesAsync(string? routeId = null)
    {
        _logger.LogInformation("Listing rules for route: {RouteId}", routeId ?? "all");
        var url = string.IsNullOrEmpty(routeId)
            ? $"{_fabricDataUrl}/api/rules"
            : $"{_fabricDataUrl}/api/routes/{Uri.EscapeDataString(routeId)}/rules";
        var response = await _httpClient.GetAsync(url);
        response.EnsureSuccessStatusCode();
        var rules = await response.Content.ReadFromJsonAsync<List<RoutingRule>>();
        return rules ?? new List<RoutingRule>();
    }

    public async Task<bool> UpdateRuleAsync(string ruleId, RuleUpdate update)
    {
        _logger.LogInformation("Updating rule: {RuleId}", ruleId);
        await _auditTrail.LogAsync("Router.UpdateRule", new { ruleId, timestamp = DateTime.UtcNow });
        var response = await _httpClient.PutAsJsonAsync($"{_fabricDataUrl}/api/rules/{Uri.EscapeDataString(ruleId)}", update);
        response.EnsureSuccessStatusCode();
        return true;
    }

    public async Task<bool> DeleteRuleAsync(string ruleId)
    {
        _logger.LogInformation("Deleting rule: {RuleId}", ruleId);
        await _auditTrail.LogAsync("Router.DeleteRule", new { ruleId, timestamp = DateTime.UtcNow });
        var response = await _httpClient.DeleteAsync($"{_fabricDataUrl}/api/rules/{Uri.EscapeDataString(ruleId)}");
        response.EnsureSuccessStatusCode();
        return true;
    }

    public async Task<bool> ReorderRulesAsync(string routeId, IEnumerable<string> ruleIds)
    {
        _logger.LogInformation("Reordering rules for route: {RouteId}", routeId);
        await _auditTrail.LogAsync("Router.ReorderRules", new { routeId, ruleIds, timestamp = DateTime.UtcNow });
        var response = await _httpClient.PostAsJsonAsync($"{_fabricDataUrl}/api/routes/{Uri.EscapeDataString(routeId)}/rules/reorder", new { ruleIds });
        response.EnsureSuccessStatusCode();
        return true;
    }

    public async Task<LoadBalancerConfig> GetLoadBalancerConfigAsync(string routeId)
    {
        _logger.LogInformation("Getting load balancer config for route: {RouteId}", routeId);
        var response = await _httpClient.GetAsync($"{_fabricDataUrl}/api/routes/{Uri.EscapeDataString(routeId)}/loadbalancer");
        response.EnsureSuccessStatusCode();
        var config = await response.Content.ReadFromJsonAsync<LoadBalancerConfig>();
        return config!;
    }

    public async Task<bool> ConfigureLoadBalancerAsync(string routeId, LoadBalancerConfig config)
    {
        _logger.LogInformation("Configuring load balancer for route: {RouteId}", routeId);
        await _auditTrail.LogAsync("Router.ConfigureLoadBalancer", new { routeId, config.Strategy, timestamp = DateTime.UtcNow });
        var response = await _httpClient.PutAsJsonAsync($"{_fabricDataUrl}/api/routes/{Uri.EscapeDataString(routeId)}/loadbalancer", config);
        response.EnsureSuccessStatusCode();
        return true;
    }

    public async Task<IEnumerable<BackendHealth>> GetBackendHealthAsync(string routeId)
    {
        _logger.LogInformation("Getting backend health for route: {RouteId}", routeId);
        var response = await _httpClient.GetAsync($"{_fabricDataUrl}/api/routes/{Uri.EscapeDataString(routeId)}/backends/health");
        response.EnsureSuccessStatusCode();
        var health = await response.Content.ReadFromJsonAsync<List<BackendHealth>>();
        return health ?? new List<BackendHealth>();
    }

    public async Task<bool> AddBackendAsync(string routeId, Backend backend)
    {
        _logger.LogInformation("Adding backend to route: {RouteId}", routeId);
        await _auditTrail.LogAsync("Router.AddBackend", new { routeId, backend.Address, timestamp = DateTime.UtcNow });
        var response = await _httpClient.PostAsJsonAsync($"{_fabricDataUrl}/api/routes/{Uri.EscapeDataString(routeId)}/backends", backend);
        response.EnsureSuccessStatusCode();
        return true;
    }

    public async Task<bool> RemoveBackendAsync(string routeId, string backendId)
    {
        _logger.LogInformation("Removing backend {BackendId} from route: {RouteId}", backendId, routeId);
        await _auditTrail.LogAsync("Router.RemoveBackend", new { routeId, backendId, timestamp = DateTime.UtcNow });
        var response = await _httpClient.DeleteAsync($"{_fabricDataUrl}/api/routes/{Uri.EscapeDataString(routeId)}/backends/{Uri.EscapeDataString(backendId)}");
        response.EnsureSuccessStatusCode();
        return true;
    }

    public async Task<bool> SetBackendWeightAsync(string routeId, string backendId, decimal weight)
    {
        _logger.LogInformation("Setting backend weight: {RouteId}/{BackendId} = {Weight}", routeId, backendId, weight);
        await _auditTrail.LogAsync("Router.SetBackendWeight", new { routeId, backendId, weight, timestamp = DateTime.UtcNow });
        var response = await _httpClient.PutAsJsonAsync(
            $"{_fabricDataUrl}/api/routes/{Uri.EscapeDataString(routeId)}/backends/{Uri.EscapeDataString(backendId)}/weight",
            new { weight });
        response.EnsureSuccessStatusCode();
        return true;
    }

    public async Task<TrafficPolicy> GetTrafficPolicyAsync(string routeId)
    {
        _logger.LogInformation("Getting traffic policy for route: {RouteId}", routeId);
        var response = await _httpClient.GetAsync($"{_fabricDataUrl}/api/routes/{Uri.EscapeDataString(routeId)}/traffic-policy");
        response.EnsureSuccessStatusCode();
        var policy = await response.Content.ReadFromJsonAsync<TrafficPolicy>();
        return policy!;
    }

    public async Task<bool> SetTrafficPolicyAsync(string routeId, TrafficPolicy policy)
    {
        _logger.LogInformation("Setting traffic policy for route: {RouteId}", routeId);
        await _auditTrail.LogAsync("Router.SetTrafficPolicy", new { routeId, timestamp = DateTime.UtcNow });
        var response = await _httpClient.PutAsJsonAsync($"{_fabricDataUrl}/api/routes/{Uri.EscapeDataString(routeId)}/traffic-policy", policy);
        response.EnsureSuccessStatusCode();
        return true;
    }

    public async Task<bool> EnableRateLimitingAsync(string routeId, RateLimitConfig config)
    {
        _logger.LogInformation("Enabling rate limiting for route: {RouteId}", routeId);
        await _auditTrail.LogAsync("Router.EnableRateLimiting", new { routeId, config.RequestsPerSecond, timestamp = DateTime.UtcNow });
        var response = await _httpClient.PostAsJsonAsync($"{_fabricDataUrl}/api/routes/{Uri.EscapeDataString(routeId)}/rate-limit", config);
        response.EnsureSuccessStatusCode();
        return true;
    }

    public async Task<bool> DisableRateLimitingAsync(string routeId)
    {
        _logger.LogInformation("Disabling rate limiting for route: {RouteId}", routeId);
        await _auditTrail.LogAsync("Router.DisableRateLimiting", new { routeId, timestamp = DateTime.UtcNow });
        var response = await _httpClient.DeleteAsync($"{_fabricDataUrl}/api/routes/{Uri.EscapeDataString(routeId)}/rate-limit");
        response.EnsureSuccessStatusCode();
        return true;
    }

    public async Task<RateLimitStatus> GetRateLimitStatusAsync(string routeId, string clientId)
    {
        _logger.LogInformation("Getting rate limit status: {RouteId}/{ClientId}", routeId, clientId);
        var response = await _httpClient.GetAsync(
            $"{_fabricDataUrl}/api/routes/{Uri.EscapeDataString(routeId)}/rate-limit/status?clientId={Uri.EscapeDataString(clientId)}");
        response.EnsureSuccessStatusCode();
        var status = await response.Content.ReadFromJsonAsync<RateLimitStatus>();
        return status!;
    }

    public async Task<bool> AddRequestHeaderAsync(string routeId, string headerName, string headerValue)
    {
        _logger.LogInformation("Adding request header {Header} to route: {RouteId}", headerName, routeId);
        await _auditTrail.LogAsync("Router.AddRequestHeader", new { routeId, headerName, timestamp = DateTime.UtcNow });
        var response = await _httpClient.PostAsJsonAsync(
            $"{_fabricDataUrl}/api/routes/{Uri.EscapeDataString(routeId)}/headers/request",
            new { name = headerName, value = headerValue });
        response.EnsureSuccessStatusCode();
        return true;
    }

    public async Task<bool> RemoveRequestHeaderAsync(string routeId, string headerName)
    {
        _logger.LogInformation("Removing request header {Header} from route: {RouteId}", headerName, routeId);
        await _auditTrail.LogAsync("Router.RemoveRequestHeader", new { routeId, headerName, timestamp = DateTime.UtcNow });
        var response = await _httpClient.DeleteAsync(
            $"{_fabricDataUrl}/api/routes/{Uri.EscapeDataString(routeId)}/headers/request/{Uri.EscapeDataString(headerName)}");
        response.EnsureSuccessStatusCode();
        return true;
    }

    public async Task<bool> AddResponseHeaderAsync(string routeId, string headerName, string headerValue)
    {
        _logger.LogInformation("Adding response header {Header} to route: {RouteId}", headerName, routeId);
        await _auditTrail.LogAsync("Router.AddResponseHeader", new { routeId, headerName, timestamp = DateTime.UtcNow });
        var response = await _httpClient.PostAsJsonAsync(
            $"{_fabricDataUrl}/api/routes/{Uri.EscapeDataString(routeId)}/headers/response",
            new { name = headerName, value = headerValue });
        response.EnsureSuccessStatusCode();
        return true;
    }

    public async Task<bool> RemoveResponseHeaderAsync(string routeId, string headerName)
    {
        _logger.LogInformation("Removing response header {Header} from route: {RouteId}", headerName, routeId);
        await _auditTrail.LogAsync("Router.RemoveResponseHeader", new { routeId, headerName, timestamp = DateTime.UtcNow });
        var response = await _httpClient.DeleteAsync(
            $"{_fabricDataUrl}/api/routes/{Uri.EscapeDataString(routeId)}/headers/response/{Uri.EscapeDataString(headerName)}");
        response.EnsureSuccessStatusCode();
        return true;
    }

    public async Task<bool> SetRequestTransformAsync(string routeId, RequestTransform transform)
    {
        _logger.LogInformation("Setting request transform for route: {RouteId}", routeId);
        await _auditTrail.LogAsync("Router.SetRequestTransform", new { routeId, timestamp = DateTime.UtcNow });
        var response = await _httpClient.PutAsJsonAsync(
            $"{_fabricDataUrl}/api/routes/{Uri.EscapeDataString(routeId)}/transforms/request", transform);
        response.EnsureSuccessStatusCode();
        return true;
    }

    public async Task<bool> SetResponseTransformAsync(string routeId, ResponseTransform transform)
    {
        _logger.LogInformation("Setting response transform for route: {RouteId}", routeId);
        await _auditTrail.LogAsync("Router.SetResponseTransform", new { routeId, timestamp = DateTime.UtcNow });
        var response = await _httpClient.PutAsJsonAsync(
            $"{_fabricDataUrl}/api/routes/{Uri.EscapeDataString(routeId)}/transforms/response", transform);
        response.EnsureSuccessStatusCode();
        return true;
    }

    public async Task<RouteMetrics> GetRouteMetricsAsync(string routeId, DateTime from, DateTime to)
    {
        _logger.LogInformation("Getting metrics for route: {RouteId}", routeId);
        var response = await _httpClient.GetAsync(
            $"{_fabricDataUrl}/api/routes/{Uri.EscapeDataString(routeId)}/metrics?from={from:O}&to={to:O}");
        response.EnsureSuccessStatusCode();
        var metrics = await response.Content.ReadFromJsonAsync<RouteMetrics>();
        return metrics!;
    }

    public async Task<IEnumerable<RouteMetrics>> GetAllRouteMetricsAsync(DateTime from, DateTime to)
    {
        _logger.LogInformation("Getting all route metrics");
        var response = await _httpClient.GetAsync($"{_fabricDataUrl}/api/routes/metrics?from={from:O}&to={to:O}");
        response.EnsureSuccessStatusCode();
        var metrics = await response.Content.ReadFromJsonAsync<List<RouteMetrics>>();
        return metrics ?? new List<RouteMetrics>();
    }

    public async Task<IEnumerable<RequestLog>> GetRequestLogsAsync(RequestLogQuery query)
    {
        _logger.LogInformation("Getting request logs");
        var response = await _httpClient.PostAsJsonAsync($"{_fabricDataUrl}/api/routes/logs/query", query);
        response.EnsureSuccessStatusCode();
        var logs = await response.Content.ReadFromJsonAsync<List<RequestLog>>();
        return logs ?? new List<RequestLog>();
    }

    public async Task<IEnumerable<RouteAlert>> GetActiveAlertsAsync()
    {
        _logger.LogInformation("Getting active alerts");
        var response = await _httpClient.GetAsync($"{_fabricDataUrl}/api/routes/alerts/active");
        response.EnsureSuccessStatusCode();
        var alerts = await response.Content.ReadFromJsonAsync<List<RouteAlert>>();
        return alerts ?? new List<RouteAlert>();
    }

    public async Task<bool> AcknowledgeAlertAsync(string alertId)
    {
        _logger.LogInformation("Acknowledging alert: {AlertId}", alertId);
        await _auditTrail.LogAsync("Router.AcknowledgeAlert", new { alertId, timestamp = DateTime.UtcNow });
        var response = await _httpClient.PostAsync($"{_fabricDataUrl}/api/routes/alerts/{Uri.EscapeDataString(alertId)}/acknowledge", null);
        response.EnsureSuccessStatusCode();
        return true;
    }

    public async Task<ServiceResponse> ProcessAsync(ServiceRequest request)
    {
        _logger.LogInformation("Processing router request: {Operation}", request.Operation);

        await _auditTrail.LogAsync("RouterProcessRequest", new
        {
            operation = request.Operation,
            parameterCount = request.Parameters.Count,
            timestamp = DateTime.UtcNow
        });

        var response = await _httpClient.PostAsJsonAsync($"{_fabricDataUrl}/api/routes/process", new
        {
            operation = request.Operation,
            parameters = request.Parameters,
            timestamp = DateTime.UtcNow
        });
        response.EnsureSuccessStatusCode();

        var responseData = await response.Content.ReadFromJsonAsync<Dictionary<string, object?>>()
            ?? new Dictionary<string, object?>();

        responseData["operation"] = request.Operation;
        responseData["processedAt"] = DateTime.UtcNow;

        return new ServiceResponse(true, responseData);
    }
}
