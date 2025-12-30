using KoreOrchestrator.Module.Models;
using Microsoft.Extensions.Logging;

namespace KoreOrchestrator.Module.Services.Implementations;

public class KoreNationIntegrationService : FabricIntegrationBase, IKoreNationIntegrationService
{
    public KoreNationIntegrationService(
        IConfiguration configuration,
        ILogger<KoreNationIntegrationService> logger)
        : base(
            "KoreNation",
            configuration["Fabric:GrpcEndpoint"] ?? "https://fabric.korenet.com:443",
            configuration["ServiceBus:Endpoint"] ?? "korenet-servicebus.servicebus.windows.net",
            configuration["Redis:ConnectionString"] ?? "redis:6379",
            logger)
    {
    }

    public async Task<KoreNationResponse> ValidateCitizenshipAsync(KoreNationRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("KoreNation: Validating citizenship for KoreId={KoreId}, Type={CitizenType}", 
            request.KoreId, request.CitizenType);

        await PublishEventAsync("KORENATION_CITIZENSHIP_VALIDATION_REQUESTED", request, ct);

        var response = new KoreNationResponse
        {
            CitizenshipId = $"KORENATION-{Guid.NewGuid():N}",
            Status = "VALIDATED",
            IsValid = true,
            CitizenshipLevel = "FULL_CITIZEN"
        };

        await PublishEventAsync("KORENATION_CITIZENSHIP_VALIDATED", response, ct);

        return response;
    }

    public async Task<KoreNationResponse> RegisterCitizenAsync(KoreNationRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("KoreNation: Registering citizen for KoreId={KoreId}", request.KoreId);

        await PublishEventAsync("KORENATION_REGISTRATION_REQUESTED", request, ct);

        var response = new KoreNationResponse
        {
            CitizenshipId = $"KORENATION-REG-{Guid.NewGuid():N}",
            Status = "REGISTERED",
            IsValid = true,
            CitizenshipLevel = "FULL_CITIZEN"
        };

        await PublishEventAsync("KORENATION_CITIZEN_REGISTERED", response, ct);

        return response;
    }
}
