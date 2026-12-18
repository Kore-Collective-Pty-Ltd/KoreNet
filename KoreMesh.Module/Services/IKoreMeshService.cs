namespace KoreMesh.Module.Services;

public interface IKoreMeshService
{
    // Health
    Task<HealthCheckResult> GetHealthAsync();
    
    // Service Discovery
    Task<ServiceInstance> RegisterServiceAsync(ServiceRegistration registration);
    Task<bool> DeregisterServiceAsync(string instanceId);
    Task<ServiceInstance> GetServiceAsync(string instanceId);
    Task<IEnumerable<ServiceInstance>> DiscoverServicesAsync(string serviceName);
    Task<IEnumerable<ServiceInstance>> GetAllServicesAsync();
    Task<bool> UpdateServiceHealthAsync(string instanceId, HealthStatus status);
    
    // Load Balancing
    Task<ServiceInstance> GetNextInstanceAsync(string serviceName, LoadBalancingStrategy strategy = LoadBalancingStrategy.RoundRobin);
    Task<bool> ConfigureLoadBalancingAsync(string serviceName, LoadBalancingConfig config);
    Task<LoadBalancingConfig> GetLoadBalancingConfigAsync(string serviceName);
    Task<InstanceMetrics> GetInstanceMetricsAsync(string instanceId);
    
    // Traffic Management
    Task<bool> ConfigureTrafficRulesAsync(string serviceName, TrafficRules rules);
    Task<TrafficRules> GetTrafficRulesAsync(string serviceName);
    Task<bool> SetTrafficWeightAsync(string instanceId, decimal weight);
    Task<bool> EnableCanaryDeploymentAsync(string serviceName, CanaryConfig config);
    Task<bool> DisableCanaryDeploymentAsync(string serviceName);
    
    // Circuit Breaker
    Task<CircuitBreakerStatus> GetCircuitBreakerStatusAsync(string serviceName);
    Task<bool> ConfigureCircuitBreakerAsync(string serviceName, CircuitBreakerConfig config);
    Task<bool> ResetCircuitBreakerAsync(string serviceName);
    Task<IEnumerable<CircuitBreakerEvent>> GetCircuitBreakerEventsAsync(string serviceName);
    
    // Retry & Timeout
    Task<bool> ConfigureRetryPolicyAsync(string serviceName, RetryPolicy policy);
    Task<RetryPolicy> GetRetryPolicyAsync(string serviceName);
    Task<bool> ConfigureTimeoutAsync(string serviceName, TimeoutConfig config);
    Task<TimeoutConfig> GetTimeoutConfigAsync(string serviceName);
    
    // Observability
    Task<MeshTopology> GetMeshTopologyAsync();
    Task<IEnumerable<ServiceDependency>> GetServiceDependenciesAsync(string serviceName);
    Task<ServiceTraffic> GetServiceTrafficAsync(string serviceName, DateTime from, DateTime to);
    Task<IEnumerable<MeshAlert>> GetMeshAlertsAsync();
    
    // Security
    Task<bool> ConfigureMTLSAsync(string serviceName, MTLSConfig config);
    Task<MTLSConfig> GetMTLSConfigAsync(string serviceName);
    Task<bool> ConfigureAuthorizationPolicyAsync(string serviceName, AuthorizationPolicy policy);
    Task<AuthorizationPolicy> GetAuthorizationPolicyAsync(string serviceName);
    
    // Configuration
    Task<MeshConfig> GetMeshConfigAsync();
    Task<bool> UpdateMeshConfigAsync(MeshConfigUpdate update);
}

// Service Types
public record ServiceRegistration(string ServiceName, string Address, int Port, IEnumerable<string> Tags, Dictionary<string, string> Metadata);
public record ServiceInstance(string InstanceId, string ServiceName, string Address, int Port, IEnumerable<string> Tags, Dictionary<string, string> Metadata, bool IsHealthy, DateTime RegisteredAt);
public enum HealthStatus { Healthy, Unhealthy, Unknown }

// Load Balancing Types
public record LoadBalancingConfig(LoadBalancingStrategy Strategy, Dictionary<string, decimal>? Weights = null);
public enum LoadBalancingStrategy { RoundRobin, LeastConnections, Random, WeightedRoundRobin, IPHash }
public record InstanceMetrics(string InstanceId, int ActiveConnections, decimal RequestsPerSecond, TimeSpan AverageLatency, decimal ErrorRate, DateTime Timestamp);

// Traffic Types
public record TrafficRules(string ServiceName, IEnumerable<TrafficRule> Rules, bool IsEnabled);
public record TrafficRule(string RuleId, string Type, string Condition, string Action, int Priority);
public record CanaryConfig(string CanaryVersion, decimal TrafficPercentage, IEnumerable<string>? TargetUsers = null);

// Circuit Breaker Types
public record CircuitBreakerStatus(string ServiceName, CircuitState State, int FailureCount, DateTime? LastFailure, DateTime Timestamp);
public enum CircuitState { Closed, Open, HalfOpen }
public record CircuitBreakerConfig(int FailureThreshold, TimeSpan ResetTimeout, TimeSpan HalfOpenTimeout);
public record CircuitBreakerEvent(string EventId, string ServiceName, CircuitState FromState, CircuitState ToState, string Reason, DateTime Timestamp);

// Retry & Timeout Types
public record RetryPolicy(int MaxRetries, TimeSpan InitialDelay, decimal BackoffMultiplier, IEnumerable<int> RetryableStatusCodes);
public record TimeoutConfig(TimeSpan RequestTimeout, TimeSpan ConnectionTimeout, TimeSpan IdleTimeout);

// Observability Types
public record MeshTopology(IEnumerable<ServiceNode> Services, IEnumerable<ServiceEdge> Edges, DateTime GeneratedAt);
public record ServiceNode(string ServiceName, int InstanceCount, HealthStatus AggregateHealth);
public record ServiceEdge(string SourceService, string TargetService, decimal RequestsPerSecond);
public record ServiceDependency(string ServiceName, string DependsOn, DependencyType Type, bool IsRequired);
public enum DependencyType { Sync, Async, Event }
public record ServiceTraffic(string ServiceName, long TotalRequests, long SuccessfulRequests, long FailedRequests, TimeSpan AverageLatency, DateTime From, DateTime To);
public record MeshAlert(string AlertId, string ServiceName, string Type, string Severity, string Message, DateTime Timestamp);

// Security Types
public record MTLSConfig(bool Enabled, string CertificatePath, string KeyPath, string CACertificatePath);
public record AuthorizationPolicy(string ServiceName, IEnumerable<AuthorizationRule> Rules, bool IsEnabled);
public record AuthorizationRule(string RuleId, string Principal, string Action, string Resource, string Effect);

// Configuration Types
public record MeshConfig(string Version, bool MTLSEnabled, bool TracingEnabled, bool MetricsEnabled, DateTime LastUpdated);
public record MeshConfigUpdate(bool? MTLSEnabled = null, bool? TracingEnabled = null, bool? MetricsEnabled = null);

public record HealthCheckResult(bool IsHealthy, string Version, DateTime Timestamp, int RegisteredServices, int HealthyInstances);
