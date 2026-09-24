using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Caching.Distributed;
using global::Common.Fabric.Audit;
using Prometheus;
using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json;
using System.Threading.Tasks;

namespace KoreNet.API.Services
{
    public interface IServiceMeshService
    {
        // Registration
        Task RegisterServiceAsync(ServiceRegistration registration);
        Task UnregisterServiceAsync(string serviceName);
        Task UpdateServiceMetadataAsync(string serviceName, Dictionary<string, string> metadata);
        Task<List<ServiceRegistration>> GetAllRegisteredServicesAsync();

        // Discovery & routing
        Task<ServiceRegistration> DiscoverServiceAsync(string serviceName);
        Task<ServiceRegistration> DiscoverServiceWithLoadBalancingAsync(string serviceName, LoadBalancingStrategy strategy = LoadBalancingStrategy.RoundRobin);
        Task SetTrafficWeightAsync(string serviceName, string targetEndpoint, int weightPercent);
        Task<List<TrafficWeight>> GetTrafficWeightsAsync(string serviceName);

        // Circuit breaker
        Task<bool> CheckCircuitBreakerAsync(string serviceName);
        Task ResetCircuitBreakerAsync(string serviceName);
        Task<CircuitBreakerState> GetCircuitBreakerStateAsync(string serviceName);

        // Call recording & stats
        Task RecordServiceCallAsync(string serviceName, bool success, TimeSpan duration);
        Task<ServiceCallStats> GetServiceCallStatsAsync(string serviceName, TimeSpan period);
        Task<List<ServiceCallRecord>> GetServiceCallHistoryAsync(string serviceName, int maxCount = 50);

        // Health & topology
        Task<List<ServiceHealth>> GetServiceHealthStatusesAsync();
        Task<ServiceHealth> GetServiceHealthAsync(string serviceName);
        Task<MeshTopology> GetMeshTopologyAsync();
        Task RecordServiceDependencyAsync(string sourceService, string targetService);

        // Retry & rate limiting
        Task<RetryPolicy> GetRetryPolicyAsync(string serviceName);
        Task SetRetryPolicyAsync(string serviceName, RetryPolicy policy);
        Task<bool> CheckRateLimitAsync(string serviceName, string clientId);
        Task SetRateLimitAsync(string serviceName, int requestsPerMinute);

        // Tracing
        Task<string> StartTraceAsync(string sourceService, string targetService, string operation);
        Task EndTraceAsync(string traceId, bool success, TimeSpan duration);
        Task<List<TraceRecord>> GetRecentTracesAsync(string serviceName, int maxCount = 20);

        // Summary
        Task<MeshSummary> GetMeshSummaryAsync();
    }

    public class ServiceMeshService : IServiceMeshService
    {
        private static readonly Counter CircuitBreakerTrips = Metrics
            .CreateCounter("korenet_circuit_breaker_trips_total",
                "Total circuit breaker trips",
                new CounterConfiguration { LabelNames = new[] { "service_name" } });

        private static readonly Counter ServiceDiscoveryRequests = Metrics
            .CreateCounter("korenet_service_discovery_requests_total",
                "Total service discovery requests",
                new CounterConfiguration { LabelNames = new[] { "service_name", "status" } });

        private static readonly Counter TrafficRouted = Metrics
            .CreateCounter("korenet_traffic_routed_total",
                "Total traffic routed through service mesh",
                new CounterConfiguration { LabelNames = new[] { "source_service", "target_service", "status" } });

        private readonly ILogger<ServiceMeshService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly INotificationOrchestrationService _notificationService;
        private readonly IDistributedCache _cache;

        private const string TrafficWeightsPrefix = "mesh:weights:";
        private const string RetryPolicyPrefix = "mesh:retry:";
        private const string RateLimitPrefix = "mesh:ratelimit:";
        private const string TraceHistoryPrefix = "mesh:traces:";
        private const string DependenciesKey = "mesh:deps";

        private static readonly DistributedCacheEntryOptions WeightsTtl =
            new() { AbsoluteExpirationRelativeToNow = TimeSpan.FromHours(12) };
        private static readonly DistributedCacheEntryOptions RetryTtl =
            new() { AbsoluteExpirationRelativeToNow = TimeSpan.FromHours(12) };
        private static readonly DistributedCacheEntryOptions RateLimitTtl =
            new() { AbsoluteExpirationRelativeToNow = TimeSpan.FromMinutes(1) };
        private static readonly DistributedCacheEntryOptions TraceTtl =
            new() { AbsoluteExpirationRelativeToNow = TimeSpan.FromHours(2) };
        private static readonly DistributedCacheEntryOptions DepsTtl =
            new() { AbsoluteExpirationRelativeToNow = TimeSpan.FromHours(24) };

        private const int CircuitBreakerThreshold = 5;
        private const int CircuitBreakerTimeoutSeconds = 30;

        private static readonly DistributedCacheEntryOptions ServiceTtl =
            new() { AbsoluteExpirationRelativeToNow = TimeSpan.FromHours(24) };
        private static readonly DistributedCacheEntryOptions BreakerTtl =
            new() { AbsoluteExpirationRelativeToNow = TimeSpan.FromHours(2) };
        private static readonly DistributedCacheEntryOptions HistoryTtl =
            new() { AbsoluteExpirationRelativeToNow = TimeSpan.FromMinutes(30) };

        private static string ServiceKey(string name) => $"mesh:svc:{name}";
        private static string BreakerKey(string name) => $"mesh:cb:{name}";
        private static string HistoryKey(string name) => $"mesh:history:{name}";
        private const string ServiceRegistryKey = "mesh:registry";

        public ServiceMeshService(
            ILogger<ServiceMeshService> logger,
            IAuditTrail auditTrail,
            INotificationOrchestrationService notificationService,
            IDistributedCache cache)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _notificationService = notificationService;
            _cache = cache;
        }

        private async Task<T?> GetAsync<T>(string key) where T : class
        {
            var raw = await _cache.GetStringAsync(key);
            return raw != null ? JsonSerializer.Deserialize<T>(raw) : null;
        }

        private async Task SetAsync<T>(string key, T value, DistributedCacheEntryOptions opts)
            => await _cache.SetStringAsync(key, JsonSerializer.Serialize(value), opts);

        private async Task AddToRegistryAsync(string serviceName)
        {
            var raw = await _cache.GetStringAsync(ServiceRegistryKey);
            var names = raw != null ? JsonSerializer.Deserialize<HashSet<string>>(raw) ?? new() : new HashSet<string>();
            if (names.Add(serviceName))
                await _cache.SetStringAsync(ServiceRegistryKey, JsonSerializer.Serialize(names), ServiceTtl);
        }

        private async Task RemoveFromRegistryAsync(string serviceName)
        {
            var raw = await _cache.GetStringAsync(ServiceRegistryKey);
            if (raw == null) return;
            var names = JsonSerializer.Deserialize<HashSet<string>>(raw) ?? new();
            if (names.Remove(serviceName))
                await _cache.SetStringAsync(ServiceRegistryKey, JsonSerializer.Serialize(names), ServiceTtl);
        }

        public async Task RegisterServiceAsync(ServiceRegistration registration)
        {
            try
            {
                _logger.LogInformation("Registering service: {ServiceName} at {Endpoint}",
                    registration.ServiceName, registration.Endpoint);

                await SetAsync(ServiceKey(registration.ServiceName), registration, ServiceTtl);
                await AddToRegistryAsync(registration.ServiceName);

                var existingBreaker = await GetAsync<CircuitBreakerState>(BreakerKey(registration.ServiceName));
                if (existingBreaker == null)
                {
                    await SetAsync(BreakerKey(registration.ServiceName), new CircuitBreakerState
                    {
                        ServiceName = registration.ServiceName,
                        State = "CLOSED",
                        ConsecutiveFailures = 0,
                        LastStateChange = DateTime.UtcNow
                    }, BreakerTtl);
                }

                await _auditTrail.LogAsync("ServiceMesh:ServiceRegistered", new
                {
                    serviceName = registration.ServiceName,
                    endpoint = registration.Endpoint,
                    version = registration.Version,
                    timestamp = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to register service {ServiceName}", registration.ServiceName);
                throw;
            }
        }

        public async Task UnregisterServiceAsync(string serviceName)
        {
            try
            {
                _logger.LogInformation("Unregistering service: {ServiceName}", serviceName);

                await _cache.RemoveAsync(ServiceKey(serviceName));
                await _cache.RemoveAsync(BreakerKey(serviceName));
                await RemoveFromRegistryAsync(serviceName);

                await _auditTrail.LogAsync("ServiceMesh:ServiceUnregistered", new
                {
                    serviceName,
                    timestamp = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to unregister service {ServiceName}", serviceName);
            }
        }

        public async Task<ServiceRegistration> DiscoverServiceAsync(string serviceName)
        {
            try
            {
                _logger.LogDebug("Discovering service: {ServiceName}", serviceName);

                var registration = await GetAsync<ServiceRegistration>(ServiceKey(serviceName));
                if (registration != null)
                {
                    ServiceDiscoveryRequests.WithLabels(serviceName, "found").Inc();
                    await _auditTrail.LogAsync("ServiceMesh:ServiceDiscovered", new
                    {
                        serviceName,
                        endpoint = registration.Endpoint,
                        timestamp = DateTime.UtcNow
                    });
                    return registration;
                }

                ServiceDiscoveryRequests.WithLabels(serviceName, "not_found").Inc();
                return null;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Service discovery failed for {ServiceName}", serviceName);
                ServiceDiscoveryRequests.WithLabels(serviceName, "error").Inc();
                throw;
            }
        }

        public async Task<bool> CheckCircuitBreakerAsync(string serviceName)
        {
            try
            {
                var breaker = await GetAsync<CircuitBreakerState>(BreakerKey(serviceName));
                if (breaker == null) return true;

                if (breaker.State == "OPEN")
                {
                    var timeSinceOpen = DateTime.UtcNow - breaker.LastStateChange;
                    if (timeSinceOpen.TotalSeconds >= CircuitBreakerTimeoutSeconds)
                    {
                        breaker.State = "HALF_OPEN";
                        breaker.LastStateChange = DateTime.UtcNow;
                        await SetAsync(BreakerKey(serviceName), breaker, BreakerTtl);

                        _logger.LogInformation("Circuit breaker for {ServiceName} moved to HALF_OPEN", serviceName);
                        await _auditTrail.LogAsync("ServiceMesh:CircuitBreakerHalfOpen", new { serviceName, timestamp = DateTime.UtcNow });
                        return true;
                    }

                    _logger.LogWarning("Circuit breaker OPEN for {ServiceName}", serviceName);
                    return false;
                }

                return true;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Circuit breaker check failed for {ServiceName}", serviceName);
                return true;
            }
        }

        public async Task RecordServiceCallAsync(string serviceName, bool success, TimeSpan duration)
        {
            try
            {
                var history = await GetAsync<List<ServiceCallRecord>>(HistoryKey(serviceName)) ?? new();
                history.Add(new ServiceCallRecord { ServiceName = serviceName, Success = success, Duration = duration, Timestamp = DateTime.UtcNow });
                if (history.Count > 100) history = history.Skip(50).ToList();
                await SetAsync(HistoryKey(serviceName), history, HistoryTtl);

                var breaker = await GetAsync<CircuitBreakerState>(BreakerKey(serviceName));
                if (breaker == null) return;

                if (success)
                {
                    if (breaker.State == "HALF_OPEN")
                    {
                        breaker.State = "CLOSED";
                        breaker.ConsecutiveFailures = 0;
                        breaker.LastStateChange = DateTime.UtcNow;
                        await SetAsync(BreakerKey(serviceName), breaker, BreakerTtl);

                        _logger.LogInformation("Circuit breaker for {ServiceName} CLOSED after successful call", serviceName);
                        await _auditTrail.LogAsync("ServiceMesh:CircuitBreakerClosed", new { serviceName, timestamp = DateTime.UtcNow });
                    }
                    else if (breaker.State == "CLOSED")
                    {
                        breaker.ConsecutiveFailures = 0;
                        await SetAsync(BreakerKey(serviceName), breaker, BreakerTtl);
                    }
                }
                else
                {
                    breaker.ConsecutiveFailures++;
                    if (breaker.ConsecutiveFailures >= CircuitBreakerThreshold || breaker.State == "HALF_OPEN")
                    {
                        breaker.State = "OPEN";
                        breaker.LastStateChange = DateTime.UtcNow;
                        await SetAsync(BreakerKey(serviceName), breaker, BreakerTtl);

                        CircuitBreakerTrips.WithLabels(serviceName).Inc();
                        _logger.LogError("Circuit breaker OPENED for {ServiceName} after {Failures} consecutive failures",
                            serviceName, breaker.ConsecutiveFailures);

                        await _notificationService.NotifyCircuitBreakerTrippedAsync(serviceName, breaker.ConsecutiveFailures);
                        await _auditTrail.LogAsync("ServiceMesh:CircuitBreakerOpened", new
                        {
                            serviceName,
                            consecutiveFailures = breaker.ConsecutiveFailures,
                            timestamp = DateTime.UtcNow
                        });
                    }
                    else
                    {
                        await SetAsync(BreakerKey(serviceName), breaker, BreakerTtl);
                    }
                }

                TrafficRouted.WithLabels("mesh", serviceName, success ? "success" : "failure").Inc();
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to record service call for {ServiceName}", serviceName);
            }
        }

        public async Task UpdateServiceMetadataAsync(string serviceName, Dictionary<string, string> metadata)
        {
            var reg = await GetAsync<ServiceRegistration>(ServiceKey(serviceName));
            if (reg == null) return;
            reg.Metadata = metadata;
            await SetAsync(ServiceKey(serviceName), reg, ServiceTtl);
            _logger.LogInformation("Updated metadata for {ServiceName}", serviceName);
        }

        public async Task<List<ServiceRegistration>> GetAllRegisteredServicesAsync()
        {
            var raw = await _cache.GetStringAsync(ServiceRegistryKey);
            if (raw == null) return new();
            var names = JsonSerializer.Deserialize<HashSet<string>>(raw) ?? new();
            var tasks = names.Select(n => GetAsync<ServiceRegistration>(ServiceKey(n)));
            var results = await Task.WhenAll(tasks);
            return results.Where(r => r != null).ToList();
        }

        public async Task<ServiceRegistration> DiscoverServiceWithLoadBalancingAsync(string serviceName, LoadBalancingStrategy strategy = LoadBalancingStrategy.RoundRobin)
        {
            var reg = await GetAsync<ServiceRegistration>(ServiceKey(serviceName));
            if (reg == null) return null;

            var weights = await GetTrafficWeightsAsync(serviceName);
            if (!weights.Any()) return reg;

            // Round-robin / weighted selection
            if (strategy == LoadBalancingStrategy.Weighted && weights.Any())
            {
                var total = weights.Sum(w => w.WeightPercent);
                var roll = new Random().Next(0, total);
                var cumulative = 0;
                foreach (var w in weights)
                {
                    cumulative += w.WeightPercent;
                    if (roll < cumulative)
                        return new ServiceRegistration { ServiceName = serviceName, Endpoint = w.TargetEndpoint, Version = reg.Version, Metadata = reg.Metadata, RegisteredAt = reg.RegisteredAt };
                }
            }

            ServiceDiscoveryRequests.WithLabels(serviceName, "lb_found").Inc();
            return reg;
        }

        public async Task SetTrafficWeightAsync(string serviceName, string targetEndpoint, int weightPercent)
        {
            var weights = await GetTrafficWeightsAsync(serviceName);
            var existing = weights.FirstOrDefault(w => w.TargetEndpoint == targetEndpoint);
            if (existing != null) existing.WeightPercent = weightPercent;
            else weights.Add(new TrafficWeight { ServiceName = serviceName, TargetEndpoint = targetEndpoint, WeightPercent = weightPercent });
            await _cache.SetStringAsync(TrafficWeightsPrefix + serviceName, JsonSerializer.Serialize(weights), WeightsTtl);
            _logger.LogInformation("Set traffic weight {Weight}% for {Service} → {Endpoint}", weightPercent, serviceName, targetEndpoint);
        }

        public async Task<List<TrafficWeight>> GetTrafficWeightsAsync(string serviceName)
        {
            var raw = await _cache.GetStringAsync(TrafficWeightsPrefix + serviceName);
            return raw != null ? JsonSerializer.Deserialize<List<TrafficWeight>>(raw) ?? new() : new();
        }

        public async Task ResetCircuitBreakerAsync(string serviceName)
        {
            var breaker = await GetAsync<CircuitBreakerState>(BreakerKey(serviceName));
            if (breaker == null) return;
            breaker.State = "CLOSED";
            breaker.ConsecutiveFailures = 0;
            breaker.LastStateChange = DateTime.UtcNow;
            await SetAsync(BreakerKey(serviceName), breaker, BreakerTtl);
            _logger.LogInformation("Circuit breaker manually reset for {ServiceName}", serviceName);
            await _auditTrail.LogAsync("ServiceMesh:CircuitBreakerReset", new { serviceName, timestamp = DateTime.UtcNow });
        }

        public async Task<CircuitBreakerState> GetCircuitBreakerStateAsync(string serviceName)
            => await GetAsync<CircuitBreakerState>(BreakerKey(serviceName))
               ?? new CircuitBreakerState { ServiceName = serviceName, State = "UNKNOWN", ConsecutiveFailures = 0, LastStateChange = DateTime.UtcNow };

        public async Task<ServiceCallStats> GetServiceCallStatsAsync(string serviceName, TimeSpan period)
        {
            var history = await GetAsync<List<ServiceCallRecord>>(HistoryKey(serviceName)) ?? new();
            var cutoff = DateTime.UtcNow - period;
            var recent = history.Where(r => r.Timestamp >= cutoff).ToList();
            if (!recent.Any())
                return new ServiceCallStats { ServiceName = serviceName, Period = period };

            return new ServiceCallStats
            {
                ServiceName = serviceName,
                Period = period,
                TotalCalls = recent.Count,
                SuccessfulCalls = recent.Count(r => r.Success),
                FailedCalls = recent.Count(r => !r.Success),
                SuccessRate = (double)recent.Count(r => r.Success) / recent.Count,
                AverageDurationMs = recent.Average(r => r.Duration.TotalMilliseconds),
                MaxDurationMs = recent.Max(r => r.Duration.TotalMilliseconds),
                MinDurationMs = recent.Min(r => r.Duration.TotalMilliseconds),
                LastCall = recent.Last().Timestamp
            };
        }

        public async Task<List<ServiceCallRecord>> GetServiceCallHistoryAsync(string serviceName, int maxCount = 50)
        {
            var history = await GetAsync<List<ServiceCallRecord>>(HistoryKey(serviceName)) ?? new();
            return history.OrderByDescending(r => r.Timestamp).Take(maxCount).ToList();
        }

        public async Task<List<ServiceHealth>> GetServiceHealthStatusesAsync()
        {
            var raw = await _cache.GetStringAsync(ServiceRegistryKey);
            if (raw == null) return new();

            var names = JsonSerializer.Deserialize<HashSet<string>>(raw) ?? new();
            var tasks = names.Select(async name =>
            {
                var reg = await GetAsync<ServiceRegistration>(ServiceKey(name));
                var breaker = await GetAsync<CircuitBreakerState>(BreakerKey(name));
                var history = await GetAsync<List<ServiceCallRecord>>(HistoryKey(name));

                var cbState = breaker?.State ?? "UNKNOWN";
                var isHealthy = reg != null && cbState == "CLOSED";

                double successRate = 0;
                TimeSpan avgResponseTime = TimeSpan.Zero;
                if (history != null && history.Count > 0)
                {
                    successRate = (double)history.Count(r => r.Success) / history.Count;
                    avgResponseTime = TimeSpan.FromTicks((long)history.Average(r => r.Duration.Ticks));
                }

                return new ServiceHealth
                {
                    ServiceName = name,
                    IsHealthy = isHealthy,
                    Status = isHealthy ? "HEALTHY" : (cbState == "OPEN" ? "CIRCUIT_OPEN" : "UNAVAILABLE"),
                    Endpoint = reg?.Endpoint ?? string.Empty,
                    Version = reg?.Version ?? string.Empty,
                    CircuitBreakerState = cbState,
                    ConsecutiveFailures = breaker?.ConsecutiveFailures ?? 0,
                    SuccessRate = successRate,
                    AverageResponseTime = avgResponseTime,
                    LastChecked = DateTime.UtcNow
                };
            });

            var results = await Task.WhenAll(tasks);
            return results.OrderBy(h => h.IsHealthy).ThenBy(h => h.ServiceName).ToList();
        }

        public async Task<ServiceHealth> GetServiceHealthAsync(string serviceName)
        {
            var all = await GetServiceHealthStatusesAsync();
            return all.FirstOrDefault(h => h.ServiceName == serviceName)
                   ?? new ServiceHealth { ServiceName = serviceName, IsHealthy = false, Status = "NOT_REGISTERED" };
        }

        public async Task<MeshTopology> GetMeshTopologyAsync()
        {
            var raw = await _cache.GetStringAsync(DependenciesKey);
            var deps = raw != null ? JsonSerializer.Deserialize<List<ServiceDependency>>(raw) ?? new() : new();
            var services = await GetAllRegisteredServicesAsync();
            return new MeshTopology
            {
                GeneratedAt = DateTime.UtcNow,
                Services = services.Select(s => s.ServiceName).ToList(),
                Dependencies = deps
            };
        }

        public async Task RecordServiceDependencyAsync(string sourceService, string targetService)
        {
            var raw = await _cache.GetStringAsync(DependenciesKey);
            var deps = raw != null ? JsonSerializer.Deserialize<List<ServiceDependency>>(raw) ?? new() : new();
            if (!deps.Any(d => d.Source == sourceService && d.Target == targetService))
            {
                deps.Add(new ServiceDependency { Source = sourceService, Target = targetService, RecordedAt = DateTime.UtcNow });
                await _cache.SetStringAsync(DependenciesKey, JsonSerializer.Serialize(deps), DepsTtl);
            }
        }

        public async Task<RetryPolicy> GetRetryPolicyAsync(string serviceName)
        {
            var raw = await _cache.GetStringAsync(RetryPolicyPrefix + serviceName);
            return raw != null ? JsonSerializer.Deserialize<RetryPolicy>(raw) : new RetryPolicy { ServiceName = serviceName, MaxAttempts = 3, BackoffMs = 500, MaxBackoffMs = 5000 };
        }

        public async Task SetRetryPolicyAsync(string serviceName, RetryPolicy policy)
        {
            policy.ServiceName = serviceName;
            await _cache.SetStringAsync(RetryPolicyPrefix + serviceName, JsonSerializer.Serialize(policy), RetryTtl);
            _logger.LogInformation("Set retry policy for {ServiceName}: {MaxAttempts} attempts, {Backoff}ms backoff", serviceName, policy.MaxAttempts, policy.BackoffMs);
        }

        public async Task<bool> CheckRateLimitAsync(string serviceName, string clientId)
        {
            var key = $"{RateLimitPrefix}{serviceName}:{clientId}";
            var raw = await _cache.GetStringAsync(key);
            var counter = raw != null ? JsonSerializer.Deserialize<RateLimitCounter>(raw) : new RateLimitCounter { Count = 0, WindowStart = DateTime.UtcNow };

            var limitRaw = await _cache.GetStringAsync(RateLimitPrefix + serviceName + ":limit");
            var limit = limitRaw != null ? int.Parse(limitRaw) : 1000;

            if ((DateTime.UtcNow - counter.WindowStart).TotalMinutes >= 1)
            {
                counter = new RateLimitCounter { Count = 0, WindowStart = DateTime.UtcNow };
            }

            if (counter.Count >= limit)
            {
                _logger.LogWarning("Rate limit exceeded for {Service}/{Client}: {Count}/{Limit}", serviceName, clientId, counter.Count, limit);
                return false;
            }

            counter.Count++;
            await _cache.SetStringAsync(key, JsonSerializer.Serialize(counter), RateLimitTtl);
            return true;
        }

        public async Task SetRateLimitAsync(string serviceName, int requestsPerMinute)
        {
            await _cache.SetStringAsync(RateLimitPrefix + serviceName + ":limit",
                requestsPerMinute.ToString(), RetryTtl);
            _logger.LogInformation("Set rate limit {Limit}/min for {ServiceName}", requestsPerMinute, serviceName);
        }

        public async Task<string> StartTraceAsync(string sourceService, string targetService, string operation)
        {
            var traceId = Guid.NewGuid().ToString("N");
            var trace = new TraceRecord
            {
                TraceId = traceId,
                SourceService = sourceService,
                TargetService = targetService,
                Operation = operation,
                StartedAt = DateTime.UtcNow,
                Completed = false
            };
            var key = TraceHistoryPrefix + sourceService;
            var traces = await GetAsync<List<TraceRecord>>(key) ?? new();
            traces.Add(trace);
            if (traces.Count > 200) traces = traces.Skip(traces.Count - 200).ToList();
            await SetAsync(key, traces, TraceTtl);
            await RecordServiceDependencyAsync(sourceService, targetService);
            return traceId;
        }

        public async Task EndTraceAsync(string traceId, bool success, TimeSpan duration)
        {
            // Search across recent traces in registry
            var raw = await _cache.GetStringAsync(ServiceRegistryKey);
            var names = raw != null ? JsonSerializer.Deserialize<HashSet<string>>(raw) ?? new() : new HashSet<string>();
            foreach (var name in names)
            {
                var key = TraceHistoryPrefix + name;
                var traces = await GetAsync<List<TraceRecord>>(key);
                if (traces == null) continue;
                var trace = traces.FirstOrDefault(t => t.TraceId == traceId);
                if (trace == null) continue;
                trace.Completed = true;
                trace.Success = success;
                trace.Duration = duration;
                trace.CompletedAt = DateTime.UtcNow;
                await SetAsync(key, traces, TraceTtl);
                return;
            }
        }

        public async Task<List<TraceRecord>> GetRecentTracesAsync(string serviceName, int maxCount = 20)
        {
            var traces = await GetAsync<List<TraceRecord>>(TraceHistoryPrefix + serviceName) ?? new();
            return traces.OrderByDescending(t => t.StartedAt).Take(maxCount).ToList();
        }

        public async Task<MeshSummary> GetMeshSummaryAsync()
        {
            var services = await GetAllRegisteredServicesAsync();
            var healthStatuses = await GetServiceHealthStatusesAsync();
            var topology = await GetMeshTopologyAsync();

            return new MeshSummary
            {
                GeneratedAt = DateTime.UtcNow,
                TotalServices = services.Count,
                HealthyServices = healthStatuses.Count(h => h.IsHealthy),
                UnhealthyServices = healthStatuses.Count(h => !h.IsHealthy),
                OpenCircuitBreakers = healthStatuses.Count(h => h.CircuitBreakerState == "OPEN"),
                TotalDependencies = topology.Dependencies.Count,
                ServiceNames = services.Select(s => s.ServiceName).OrderBy(s => s).ToList()
            };
        }
    }

    public class ServiceRegistration
    {
        public string ServiceName { get; set; }
        public string Endpoint { get; set; }
        public string Version { get; set; }
        public Dictionary<string, string> Metadata { get; set; }
        public DateTime RegisteredAt { get; set; }
    }

    public class CircuitBreakerState
    {
        public string ServiceName { get; set; }
        public string State { get; set; }
        public int ConsecutiveFailures { get; set; }
        public DateTime LastStateChange { get; set; }
    }

    public class ServiceCallRecord
    {
        public string ServiceName { get; set; }
        public bool Success { get; set; }
        public TimeSpan Duration { get; set; }
        public DateTime Timestamp { get; set; }
    }

    public class ServiceHealth
    {
        public string ServiceName { get; set; }
        public string Endpoint { get; set; }
        public string Version { get; set; }
        public bool IsHealthy { get; set; }
        public string Status { get; set; }
        public double SuccessRate { get; set; }
        public TimeSpan AverageResponseTime { get; set; }
        public string CircuitBreakerState { get; set; }
        public int ConsecutiveFailures { get; set; }
        public DateTime LastChecked { get; set; }
    }

    public class TrafficWeight
    {
        public string ServiceName { get; set; }
        public string TargetEndpoint { get; set; }
        public int WeightPercent { get; set; }
    }

    public class ServiceCallStats
    {
        public string ServiceName { get; set; }
        public TimeSpan Period { get; set; }
        public int TotalCalls { get; set; }
        public int SuccessfulCalls { get; set; }
        public int FailedCalls { get; set; }
        public double SuccessRate { get; set; }
        public double AverageDurationMs { get; set; }
        public double MaxDurationMs { get; set; }
        public double MinDurationMs { get; set; }
        public DateTime LastCall { get; set; }
    }

    public class ServiceDependency
    {
        public string Source { get; set; }
        public string Target { get; set; }
        public DateTime RecordedAt { get; set; }
    }

    public class MeshTopology
    {
        public DateTime GeneratedAt { get; set; }
        public List<string> Services { get; set; }
        public List<ServiceDependency> Dependencies { get; set; }
    }

    public class RetryPolicy
    {
        public string ServiceName { get; set; }
        public int MaxAttempts { get; set; }
        public int BackoffMs { get; set; }
        public int MaxBackoffMs { get; set; }
        public bool UseExponentialBackoff { get; set; } = true;
    }

    public class RateLimitCounter
    {
        public int Count { get; set; }
        public DateTime WindowStart { get; set; }
    }

    public class TraceRecord
    {
        public string TraceId { get; set; }
        public string SourceService { get; set; }
        public string TargetService { get; set; }
        public string Operation { get; set; }
        public DateTime StartedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
        public bool Completed { get; set; }
        public bool Success { get; set; }
        public TimeSpan Duration { get; set; }
    }

    public class MeshSummary
    {
        public DateTime GeneratedAt { get; set; }
        public int TotalServices { get; set; }
        public int HealthyServices { get; set; }
        public int UnhealthyServices { get; set; }
        public int OpenCircuitBreakers { get; set; }
        public int TotalDependencies { get; set; }
        public List<string> ServiceNames { get; set; }
    }

    public enum LoadBalancingStrategy
    {
        RoundRobin,
        Weighted,
        LeastConnections,
        Random
    }
}
