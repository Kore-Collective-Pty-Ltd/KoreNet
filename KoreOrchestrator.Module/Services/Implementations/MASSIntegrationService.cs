using KoreOrchestrator.Module.Models;
using Microsoft.Extensions.Logging;

namespace KoreOrchestrator.Module.Services.Implementations;

public class MASSIntegrationService : FabricIntegrationBase, IMASSIntegrationService
{
    public MASSIntegrationService(
        IConfiguration configuration,
        ILogger<MASSIntegrationService> logger)
        : base(
            "MASS",
            configuration["Fabric:GrpcEndpoint"] ?? "https://fabric.korenet.com:443",
            configuration["ServiceBus:Endpoint"] ?? "korenet-servicebus.servicebus.windows.net",
            configuration["Redis:ConnectionString"] ?? "redis:6379",
            logger)
    {
    }

    public Task<MASSResponse> ExecuteMASSWorkflowAsync(MASSRequest request, CancellationToken ct = default)
    {
        _logger.LogError("PRODUCTION: ExecuteMASSWorkflowAsync requires real MASS workflow service integration");
        throw new InvalidOperationException($"MASS workflow execution requires real MASS workflow service integration. No Guid.NewGuid() workflow ID generation or hardcoded status allowed in production. KoreId: {request.KoreId}");
    }

    public Task<MASSResponse> ValidateMASSPersonaAsync(MASSRequest request, CancellationToken ct = default)
    {
        _logger.LogError("PRODUCTION: ValidateMASSPersonaAsync requires real MASS persona validation service");
        throw new InvalidOperationException($"MASS persona validation requires real MASS persona validation service. No Guid.NewGuid() workflow ID generation or hardcoded permissions allowed in production. KoreId: {request.KoreId}");
    }
}
