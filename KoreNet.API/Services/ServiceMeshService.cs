using Microsoft.Extensions.Logging;
using global::Common.Fabric.Audit;
using Prometheus;
using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Linq;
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

        private readonly ConcurrentDictionary<string, ServiceRegistration> _serviceRegistry = new();
        private readonly ConcurrentDictionary<string, CircuitBreakerState> _circuitBreakers = new();
        private readonly ConcurrentDictionary<string, List<ServiceCallRecord>> _callHistory = new();

        private const int CircuitBreakerThreshold = 5;
        private const int CircuitBreakerTimeoutSeconds = 30;

        public ServiceMeshService(
            ILogger<ServiceMeshService> logger,
            IAuditTrail auditTrail,
            INotificationOrchestrationService notificationService)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _notificationService = notificationService;
        }

        public async Task RegisterServiceAsync(ServiceRegistration registration)
        {
            try
            {
                _logger.LogInformation("Registering service: {ServiceName} at {Endpoint}",
                    registration.ServiceName, registration.Endpoint);

                _serviceRegistry.AddOrUpdate(registration.ServiceName, registration, (key, old) => registration);

                _circuitBreakers.TryAdd(registration.ServiceName, new CircuitBreakerState
                {
                    ServiceName = registration.ServiceName,
                    State = "CLOSED",
                    ConsecutiveFailures = 0,
                    LastStateChange = DateTime.UtcNow
                });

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

                _serviceRegistry.TryRemove(serviceName, out _);
                _circuitBreakers.TryRemove(serviceName, out _);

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

                if (_serviceRegistry.TryGetValue(serviceName, out var registration))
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
                if (!_circuitBreakers.TryGetValue(serviceName, out var breaker))
                {
                    return true;
                }

                if (breaker.State == "OPEN")
                {
                    var timeSinceOpen = DateTime.UtcNow - breaker.LastStateChange;

                    if (timeSinceOpen.TotalSeconds >= CircuitBreakerTimeoutSeconds)
                    {
                        breaker.State = "HALF_OPEN";
                        breaker.LastStateChange = DateTime.UtcNow;

                        _logger.LogInformation("Circuit breaker for {ServiceName} moved to HALF_OPEN", serviceName);

                        await _auditTrail.LogAsync("ServiceMesh:CircuitBreakerHalfOpen", new
                        {
                            serviceName,
                            timestamp = DateTime.UtcNow
                        });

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
                if (!_callHistory.ContainsKey(serviceName))
                {
                    _callHistory[serviceName] = new List<ServiceCallRecord>();
                }

                var record = new ServiceCallRecord
                {
                    ServiceName = serviceName,
                    Success = success,
                    Duration = duration,
                    Timestamp = DateTime.UtcNow
                };

                _callHistory[serviceName].Add(record);

                if (_callHistory[serviceName].Count > 100)
                {
                    _callHistory[serviceName] = _callHistory[serviceName].Skip(50).ToList();
                }

                if (!_circuitBreakers.TryGetValue(serviceName, out var breaker))
                {
                    return;
                }

                if (success)
                {
                    if (breaker.State == "HALF_OPEN")
                    {
                        breaker.State = "CLOSED";
                        breaker.ConsecutiveFailures = 0;
                        breaker.LastStateChange = DateTime.UtcNow;

                        _logger.LogInformation("Circuit breaker for {ServiceName} CLOSED after successful call", serviceName);

                        await _auditTrail.LogAsync("ServiceMesh:CircuitBreakerClosed", new
                        {
                            serviceName,
                            timestamp = DateTime.UtcNow
                        });
                    }
                    else if (breaker.State == "CLOSED")
                    {
                        breaker.ConsecutiveFailures = 0;
                    }
                }
                else
                {
                    breaker.ConsecutiveFailures++;

                    if (breaker.ConsecutiveFailures >= CircuitBreakerThreshold)
                    {
                        breaker.State = "OPEN";
                        breaker.LastStateChange = DateTime.UtcNow;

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
            var healthStatuses = new List<ServiceHealth>();

            foreach (var (serviceName, registration) in _serviceRegistry)
            {
                var recentCalls = _callHistory.GetValueOrDefault(serviceName, new List<ServiceCallRecord>())
                    .TakeLast(20)
                    .ToList();

                var successRate = recentCalls.Any() ? (double)recentCalls.Count(c => c.Success) / recentCalls.Count : 1.0;
                var avgDuration = recentCalls.Any() ? TimeSpan.FromMilliseconds(recentCalls.Average(c => c.Duration.TotalMilliseconds)) : TimeSpan.Zero;

                var circuitBreakerState = _circuitBreakers.TryGetValue(serviceName, out var breaker) ? breaker.State : "UNKNOWN";

                var health = new ServiceHealth
                {
                    ServiceName = serviceName,
                    Endpoint = registration.Endpoint,
                    IsHealthy = successRate > 0.7 && circuitBreakerState != "OPEN",
                    SuccessRate = successRate,
                    AverageResponseTime = avgDuration,
                    CircuitBreakerState = circuitBreakerState,
                    LastChecked = DateTime.UtcNow
                };

                healthStatuses.Add(health);
            }

            return await Task.FromResult(healthStatuses);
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
        public bool IsHealthy { get; set; }
        public double SuccessRate { get; set; }
        public TimeSpan AverageResponseTime { get; set; }
        public string CircuitBreakerState { get; set; }
        public DateTime LastChecked { get; set; }
    }
}
