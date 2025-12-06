using Common.Fabric.Services;

namespace UAL.Module.Services;

/// <summary>
/// UAL Module Service Interface - Provides module-level operations for the Universal Abstraction Layer
/// Version 7.7.7 - Military-Sovereign Omniversal Universal Integration
/// </summary>
public interface IUALModuleService
{
    Task<UALModuleResult> ProcessAsync(UALModuleRequest request, CancellationToken cancellationToken = default);
    Task<UALModuleHealthResult> GetHealthAsync();
    Task<UALModuleCapabilities> GetCapabilitiesAsync();
}

public record UALModuleRequest(
    string Operation, 
    Dictionary<string, object> Parameters,
    string? SignerId = null,
    Dictionary<string, string>? Metadata = null
);

public record UALModuleResult(
    bool Success, 
    string Message, 
    Dictionary<string, object> Data,
    string? OperationId = null,
    DateTime? CompletedAt = null
);

public record UALModuleHealthResult(
    bool IsHealthy, 
    string Version, 
    DateTime Timestamp,
    Dictionary<string, string> ComponentStatus
);

public record UALModuleCapabilities(
    string Version,
    List<string> SupportedOperations,
    List<string> SupportedChannels,
    List<string> SupportedEntityTypes,
    bool MultiSigEnabled,
    bool ComplianceEnabled,
    bool OrchestrationEnabled
);
