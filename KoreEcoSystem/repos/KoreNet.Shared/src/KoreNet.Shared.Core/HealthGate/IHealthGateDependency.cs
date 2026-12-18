namespace KoreNet.Shared.Core.HealthGate;

public interface IHealthGateDependency
{
    string DependencyName { get; }
    string EndpointUrl { get; }
    Task<HealthGateCheckResult> CheckAsync(CancellationToken cancellationToken = default);
}
