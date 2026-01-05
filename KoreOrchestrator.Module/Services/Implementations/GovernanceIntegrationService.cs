using KoreOrchestrator.Module.Models;
using Microsoft.Extensions.Logging;

namespace KoreOrchestrator.Module.Services.Implementations;

public class GovernanceIntegrationService : FabricIntegrationBase, IGovernanceIntegrationService
{
    public GovernanceIntegrationService(
        IConfiguration configuration,
        ILogger<GovernanceIntegrationService> logger)
        : base(
            "Governance",
            configuration["Fabric:GrpcEndpoint"] ?? "https://fabric.korenet.com:443",
            configuration["ServiceBus:Endpoint"] ?? "korenet-servicebus.servicebus.windows.net",
            configuration["Redis:ConnectionString"] ?? "redis:6379",
            logger)
    {
    }

    public Task<GovernanceResponse> ValidateGovernanceAsync(GovernanceRequest request, CancellationToken ct = default)
    {
        _logger.LogError("PRODUCTION: ValidateGovernanceAsync requires real governance service integration");
        throw new InvalidOperationException($"Governance validation requires real governance service integration. No Guid.NewGuid() governance ID generation or hardcoded approval status allowed in production. KoreId: {request.KoreId}");
    }

    public Task<GovernanceResponse> RequestApprovalAsync(GovernanceRequest request, CancellationToken ct = default)
    {
        _logger.LogError("PRODUCTION: RequestApprovalAsync requires real governance approval workflow service");
        throw new InvalidOperationException($"Governance approval request requires real governance approval workflow service. No Guid.NewGuid() governance ID generation or hardcoded approval status allowed in production. KoreId: {request.KoreId}");
    }
}
