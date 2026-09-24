namespace KoreRouter.Module.Services;

public interface IKoreRouterService
{
    // Health
    Task<HealthCheckResult> GetHealthAsync();
    
    // Route Management
    Task<Route> CreateRouteAsync(CreateRouteRequest request);
    Task<Route> GetRouteAsync(string routeId);
    Task<IEnumerable<Route>> ListRoutesAsync(RouteQuery query);
    Task<bool> UpdateRouteAsync(string routeId, RouteUpdate update);
    Task<bool> DeleteRouteAsync(string routeId);
    Task<bool> EnableRouteAsync(string routeId);
    Task<bool> DisableRouteAsync(string routeId);
    
    // Routing Rules
    Task<RoutingRule> CreateRuleAsync(CreateRuleRequest request);
    Task<RoutingRule> GetRuleAsync(string ruleId);
    Task<IEnumerable<RoutingRule>> ListRulesAsync(string? routeId = null);
    Task<bool> UpdateRuleAsync(string ruleId, RuleUpdate update);
    Task<bool> DeleteRuleAsync(string ruleId);
    Task<bool> ReorderRulesAsync(string routeId, IEnumerable<string> ruleIds);
    
    // Load Balancing
    Task<LoadBalancerConfig> GetLoadBalancerConfigAsync(string routeId);
    Task<bool> ConfigureLoadBalancerAsync(string routeId, LoadBalancerConfig config);
    Task<IEnumerable<BackendHealth>> GetBackendHealthAsync(string routeId);
    Task<bool> AddBackendAsync(string routeId, Backend backend);
    Task<bool> RemoveBackendAsync(string routeId, string backendId);
    Task<bool> SetBackendWeightAsync(string routeId, string backendId, decimal weight);
    
    // Traffic Management
    Task<TrafficPolicy> GetTrafficPolicyAsync(string routeId);
    Task<bool> SetTrafficPolicyAsync(string routeId, TrafficPolicy policy);
    Task<bool> EnableRateLimitingAsync(string routeId, RateLimitConfig config);
    Task<bool> DisableRateLimitingAsync(string routeId);
    Task<RateLimitStatus> GetRateLimitStatusAsync(string routeId, string clientId);
    
    // Request/Response Transformation
    Task<bool> AddRequestHeaderAsync(string routeId, string headerName, string headerValue);
    Task<bool> RemoveRequestHeaderAsync(string routeId, string headerName);
    Task<bool> AddResponseHeaderAsync(string routeId, string headerName, string headerValue);
    Task<bool> RemoveResponseHeaderAsync(string routeId, string headerName);
    Task<bool> SetRequestTransformAsync(string routeId, RequestTransform transform);
    Task<bool> SetResponseTransformAsync(string routeId, ResponseTransform transform);
    
    // Monitoring & Analytics
    Task<RouteMetrics> GetRouteMetricsAsync(string routeId, DateTime from, DateTime to);
    Task<IEnumerable<RouteMetrics>> GetAllRouteMetricsAsync(DateTime from, DateTime to);
    Task<IEnumerable<RequestLog>> GetRequestLogsAsync(RequestLogQuery query);
    Task<IEnumerable<RouteAlert>> GetActiveAlertsAsync();
    Task<bool> AcknowledgeAlertAsync(string alertId);
    
    // Generic Service Processing
    Task<ServiceResponse> ProcessAsync(ServiceRequest request);
}

// Route Types
public record CreateRouteRequest(string Name, string Path, IEnumerable<string> Methods, string TargetService, int Priority = 0);
public record Route(string RouteId, string Name, string Path, IEnumerable<string> Methods, string TargetService, int Priority, bool IsEnabled, DateTime CreatedAt);
public record RouteQuery(bool? IsEnabled = null, string? PathContains = null, int Limit = 100);
public record RouteUpdate(string? Name = null, string? Path = null, IEnumerable<string>? Methods = null, string? TargetService = null, int? Priority = null);

// Rule Types
public record CreateRuleRequest(string RouteId, string Name, string Condition, string Action, int Priority = 0);
public record RoutingRule(string RuleId, string RouteId, string Name, string Condition, string Action, int Priority, bool IsEnabled, DateTime CreatedAt);
public record RuleUpdate(string? Name = null, string? Condition = null, string? Action = null, int? Priority = null, bool? IsEnabled = null);

// Load Balancer Types
public record LoadBalancerConfig(LoadBalancerStrategy Strategy, bool HealthCheckEnabled, TimeSpan HealthCheckInterval, Dictionary<string, decimal>? Weights = null);
public enum LoadBalancerStrategy { RoundRobin, LeastConnections, Random, WeightedRoundRobin, IPHash }
public record Backend(string BackendId, string Address, int Port, decimal Weight, bool IsHealthy);
public record BackendHealth(string BackendId, bool IsHealthy, TimeSpan Latency, DateTime LastChecked, string? ErrorMessage);

// Traffic Types
public record TrafficPolicy(bool RetryEnabled, int MaxRetries, TimeSpan Timeout, bool CircuitBreakerEnabled, int FailureThreshold);
public record RateLimitConfig(int RequestsPerSecond, int BurstSize, RateLimitAction Action);
public enum RateLimitAction { Reject, Queue, Throttle }
public record RateLimitStatus(string RouteId, string ClientId, int CurrentRequests, int Limit, DateTime WindowResets, bool IsLimited);

// Transform Types
public record RequestTransform(Dictionary<string, string>? AddHeaders = null, IEnumerable<string>? RemoveHeaders = null, string? RewritePath = null);
public record ResponseTransform(Dictionary<string, string>? AddHeaders = null, IEnumerable<string>? RemoveHeaders = null, int? OverrideStatusCode = null);

// Monitoring Types
public record RouteMetrics(string RouteId, long TotalRequests, long SuccessfulRequests, long FailedRequests, TimeSpan AverageLatency, decimal ErrorRate, DateTime From, DateTime To);
public record RequestLog(string RequestId, string RouteId, string Method, string Path, int StatusCode, TimeSpan Duration, DateTime Timestamp);
public record RequestLogQuery(string? RouteId = null, int? StatusCode = null, DateTime? From = null, DateTime? To = null, int Limit = 100);
public record RouteAlert(string AlertId, string RouteId, string Type, string Severity, string Message, DateTime CreatedAt, bool IsAcknowledged);

public record HealthCheckResult(bool IsHealthy, string Version, DateTime Timestamp, int ActiveRoutes, long TotalRequests);

// Service Request/Response Types for generic processing
public record ServiceRequest(string Operation, Dictionary<string, object> Parameters);
public record ServiceResponse(bool Success, Dictionary<string, object?> Data, string? ErrorMessage = null);
