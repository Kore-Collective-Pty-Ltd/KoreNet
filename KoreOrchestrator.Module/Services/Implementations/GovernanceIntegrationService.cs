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

    public async Task<GovernanceResponse> ValidateGovernanceAsync(GovernanceRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("Governance: Validating governance for KoreId={KoreId}, Type={GovernanceType}", 
            request.KoreId, request.GovernanceType);

        await PublishEventAsync("GOVERNANCE_VALIDATION_REQUESTED", request, ct);

        var response = new GovernanceResponse
        {
            GovernanceId = $"GOVERNANCE-{Guid.NewGuid():N}",
            Status = "VALIDATED",
            Approved = true,
            ApprovalLevel = "EXECUTIVE"
        };

        await PublishEventAsync("GOVERNANCE_VALIDATED", response, ct);

        return response;
    }

    public async Task<GovernanceResponse> RequestApprovalAsync(GovernanceRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("Governance: Requesting approval for KoreId={KoreId}", request.KoreId);

        await PublishEventAsync("GOVERNANCE_APPROVAL_REQUESTED", request, ct);

        var response = new GovernanceResponse
        {
            GovernanceId = $"GOVERNANCE-APPROVAL-{Guid.NewGuid():N}",
            Status = "PENDING_APPROVAL",
            Approved = false,
            ApprovalLevel = "BOARD"
        };

        await PublishEventAsync("GOVERNANCE_APPROVAL_PENDING", response, ct);

        return response;
    }
}
