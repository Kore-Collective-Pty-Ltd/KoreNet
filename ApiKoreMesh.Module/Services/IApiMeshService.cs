namespace ApiKoreMesh.Module.Services;

public interface IApiMeshService
{
    Task<MeshRoutingResult> RouteRequestAsync(MeshRoutingRequest request);
    Task<LoadBalancerStatus> GetLoadBalancerStatusAsync();
    Task<IEnumerable<ServiceEndpoint>> GetAvailableEndpointsAsync(string serviceName);
    Task<MeshHealthReport> GetMeshHealthAsync();
    Task<bool> RegisterServiceAsync(ServiceRegistration registration);
    Task<bool> DeregisterServiceAsync(string serviceId);
    Task<CircuitBreakerStatus> GetCircuitBreakerStatusAsync(string serviceName);
    Task<bool> TripCircuitBreakerAsync(string serviceName, string reason);
    Task<bool> ResetCircuitBreakerAsync(string serviceName);
    Task<RateLimitStatus> GetRateLimitStatusAsync(string clientId);
    Task<bool> ConfigureRateLimitAsync(string clientId, RateLimitConfig config);
    Task<IEnumerable<MeshMetric>> GetMeshMetricsAsync(DateTime from, DateTime to);
    Task<TrafficAnalysis> AnalyzeTrafficAsync(string serviceName, TimeSpan window);
    Task<bool> UpdateRoutingRulesAsync(RoutingRuleSet rules);
    Task<RoutingRuleSet> GetRoutingRulesAsync();
}

public record MeshRoutingRequest(string ServiceName, string Method, string Path, Dictionary<string, string> Headers, string? Body);
public record MeshRoutingResult(bool Success, string TargetEndpoint, int ResponseCode, string? ResponseBody, TimeSpan Latency);
public record LoadBalancerStatus(string Algorithm, int ActiveConnections, int TotalEndpoints, int HealthyEndpoints, DateTime LastHealthCheck);
public record ServiceEndpoint(string ServiceId, string Url, int Weight, bool IsHealthy, DateTime LastCheck, Dictionary<string, string> Metadata);
public record MeshHealthReport(string Status, int TotalServices, int HealthyServices, int DegradedServices, int UnhealthyServices, Dictionary<string, string> ServiceStatuses);
public record ServiceRegistration(string ServiceId, string ServiceName, string Url, int Weight, Dictionary<string, string> Metadata, string[] HealthCheckEndpoints);
public record CircuitBreakerStatus(string ServiceName, string State, int FailureCount, int SuccessCount, DateTime? LastFailure, DateTime? LastSuccess, TimeSpan? TimeUntilReset);
public record RateLimitStatus(string ClientId, int RequestsRemaining, int RequestLimit, TimeSpan WindowRemaining, bool IsThrottled);
public record RateLimitConfig(int RequestsPerMinute, int RequestsPerHour, int BurstLimit, bool EnableThrottling);
public record MeshMetric(DateTime Timestamp, string ServiceName, string MetricName, double Value, Dictionary<string, string> Tags);
public record TrafficAnalysis(string ServiceName, long TotalRequests, double AverageLatencyMs, double P95LatencyMs, double P99LatencyMs, double ErrorRate, Dictionary<string, long> StatusCodeDistribution);
public record RoutingRuleSet(string Version, List<RoutingRule> Rules, DateTime LastUpdated);
public record RoutingRule(string Name, string Pattern, string TargetService, int Priority, Dictionary<string, string> Conditions);
