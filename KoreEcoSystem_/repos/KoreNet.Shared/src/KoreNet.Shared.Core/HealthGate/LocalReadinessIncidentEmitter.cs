using System.Text.Json;
using Microsoft.Extensions.Logging;

namespace KoreNet.Shared.Core.HealthGate;

public sealed class LocalReadinessIncidentEmitter : IReadinessIncidentEmitter
{
    private readonly ILogger<LocalReadinessIncidentEmitter> _logger;

    public LocalReadinessIncidentEmitter(ILogger<LocalReadinessIncidentEmitter> logger) => _logger = logger;

    public Task EmitReadinessIncidentAsync(HealthGateResult gateResult, CancellationToken cancellationToken = default)
    {
        var incident = new
        {
            Type = "ReadinessIncident",
            Timestamp = DateTimeOffset.UtcNow,
            Passed = gateResult.Passed,
            FailedDependencies = gateResult.FailedChecks.Select(f => new { f.DependencyName, f.ErrorMessage, f.ResponseTime, f.CheckedAt }),
            MachineName = Environment.MachineName
        };
        _logger.LogCritical("READINESS_INCIDENT: {Incident}", JsonSerializer.Serialize(incident, new JsonSerializerOptions { WriteIndented = true }));
        return Task.CompletedTask;
    }
}
