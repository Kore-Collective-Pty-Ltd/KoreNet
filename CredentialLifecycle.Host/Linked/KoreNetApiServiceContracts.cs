using Microsoft.AspNetCore.Mvc;

// Compile-time contracts for the KoreNet.API service surface that the linked
// Helpers (LiveHealthResponses, ProductionEndpointHelper) resolve via DI.
// The host never registers implementations: the health probes are optional
// (GetService -> null) and the endpoint resolver remains unregistered exactly
// as in the upstream host, so runtime behaviour is unchanged.
namespace KoreNet.API.Services
{
    public interface ILiveDependencyHealthService
    {
        Task<LiveHealthProbeResult> ProbeHealthAsync(string serviceName, CancellationToken ct = default);
        Task<LiveHealthProbeResult> ProbeReadinessAsync(string serviceName, CancellationToken ct = default);
    }

    public sealed class LiveHealthProbeResult
    {
        public bool Healthy { get; init; }
        public bool Ready { get; init; }
        public object Payload { get; init; } = new { };
    }

    public interface IProductionEndpointResolver
    {
        IActionResult Resolve(string operation, string serviceName, object? request = null);
        Task<IActionResult> ResolveAsync(
            string operation,
            string serviceName,
            object? request = null,
            CancellationToken ct = default);
    }
}
