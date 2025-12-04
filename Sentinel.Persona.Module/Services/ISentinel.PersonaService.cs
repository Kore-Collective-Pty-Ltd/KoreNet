namespace Sentinel.Persona.Module.Services;

public interface ISentinelPersonaService
{
    Task<ServiceResult> ProcessAsync(ServiceRequest request, CancellationToken cancellationToken = default);
    Task<ServiceResult> TrainPersonaAsync(string personaName, TrainingRequest request, CancellationToken cancellationToken = default);
    Task<ServiceResult> TrainAllPersonasAsync(CancellationToken cancellationToken = default);
    Task<PersonaStatus> GetPersonaStatusAsync(string personaName, CancellationToken cancellationToken = default);
    Task<HealthCheckResult> GetHealthAsync();
}

public record ServiceRequest(string Operation, Dictionary<string, object>? Parameters = null);
public record ServiceResult(bool Success, string Message, Dictionary<string, object> Data);
public record TrainingRequest(string? ModuleName = null, bool RunAllModules = false);
public record PersonaStatus(string Name, string Status, int TrainingCompletion, DateTime LastTrainingDate);
public record HealthCheckResult(bool IsHealthy, string Version, DateTime Timestamp);
