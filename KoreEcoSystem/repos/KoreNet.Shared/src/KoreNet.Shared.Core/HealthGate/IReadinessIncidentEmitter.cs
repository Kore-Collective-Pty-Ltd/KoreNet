namespace KoreNet.Shared.Core.HealthGate;

public interface IReadinessIncidentEmitter
{
    Task EmitReadinessIncidentAsync(HealthGateResult gateResult, CancellationToken cancellationToken = default);
}
