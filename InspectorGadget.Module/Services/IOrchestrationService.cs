using InspectorGadget.Module.Models;

namespace InspectorGadget.Module.Services;

public interface IOrchestrationService
{
    Task<OrchestrationStatusResult> GetOrchestrationStatusAsync();
    Task<OrchestrationExecuteResult> ExecuteOrchestrationAsync(OrchestrationExecuteRequest request);
    Task<CrossIntegrationValidationResult> ValidateCrossIntegrationAsync();
}

public interface IMonitoringService
{
    Task<SystemMonitoringResult> GetSystemMonitoringAsync(MonitoringQueryRequest request);
    Task<List<ServiceHealthStatus>> CheckAllServicesHealthAsync();
    Task<APOPipelineStatus> GetAPOPipelineStatusAsync();
    Task<LedgerMonitoringStatus> GetLedgerStatusAsync();
    Task<UETRMonitoringStatus> GetUETRStatusAsync();
}
