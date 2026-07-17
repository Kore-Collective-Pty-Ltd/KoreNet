using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;

namespace Sentinel.Core.Services.Integration;

public interface IServiceMeshService
{
    Task<Models.ServiceCallResult<TResponse>> CallServiceAsync<TRequest, TResponse>(Models.ServiceCallRequest<TRequest> request, CancellationToken cancellationToken = default);
    Task<Models.CircuitBreakerStatus> GetCircuitBreakerStatusAsync(string serviceName, CancellationToken cancellationToken = default);
    Task RegisterServiceAsync(Models.ServiceRegistration registration, CancellationToken cancellationToken = default);
    Task DeregisterServiceAsync(string serviceId, CancellationToken cancellationToken = default);
    Task<IEnumerable<Models.ServiceInstance>> DiscoverServicesAsync(string serviceName, CancellationToken cancellationToken = default);
    Task<Models.LoadBalancingDecision> GetNextServiceInstanceAsync(string serviceName, Models.LoadBalancingStrategy strategy, CancellationToken cancellationToken = default);
    Task<Models.RetryPolicy> GetRetryPolicyAsync(string serviceName, CancellationToken cancellationToken = default);
    Task<Models.MeshMetrics> GetMeshMetricsAsync(CancellationToken cancellationToken = default);
}
