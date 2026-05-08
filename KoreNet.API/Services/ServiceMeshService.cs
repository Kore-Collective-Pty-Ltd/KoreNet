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
        Task RegisterServiceAsync(ServiceRegistration registration);
        Task UnregisterServiceAsync(string serviceName);
        Task<ServiceRegistration> DiscoverServiceAsync(string serviceName);
        Task<bool> CheckCircuitBreakerAsync(string serviceName);
        Task RecordServiceCallAsync(string serviceName, bool success, TimeSpan duration);
        Task<List<ServiceHealth>> GetServiceHealthStatusesAsync();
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
                    if (breaker.ConsecutiveFailures >= CircuitBreakerThreshold)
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

        public async Task<List<ServiceHealth>> GetServiceHealthStatusesAsync()
        {
            var raw = await _cache.GetStringAsync(ServiceRegistryKey);
            if (raw == null) return new List<ServiceHealth>();

            var names = JsonSerializer.Deserialize<HashSet<string>>(raw) ?? new();
            var tasks = names.Select(async name =>
            {
                var reg = await GetAsync<ServiceRegistration>(ServiceKey(name));
                var breaker = await GetAsync<CircuitBreakerState>(BreakerKey(name));

                var isAvailable = reg != null;
                var cbState = breaker?.State ?? "UNKNOWN";
                var isHealthy = isAvailable && cbState == "CLOSED";

                return new ServiceHealth
                {
                    ServiceName = name,
                    IsHealthy = isHealthy,
                    Status = isHealthy ? "HEALTHY" : (cbState == "OPEN" ? "CIRCUIT_OPEN" : "UNAVAILABLE"),
                    Endpoint = reg?.Endpoint ?? string.Empty,
                    Version = reg?.Version ?? string.Empty,
                    CircuitBreakerState = cbState,
                    ConsecutiveFailures = breaker?.ConsecutiveFailures ?? 0,
                    LastChecked = DateTime.UtcNow
                };
            });

            var results = await Task.WhenAll(tasks);
            return results.OrderBy(h => h.IsHealthy).ThenBy(h => h.ServiceName).ToList();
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
}
