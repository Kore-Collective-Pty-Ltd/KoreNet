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

    public Task<KoreNationResponse> ValidateCitizenshipAsync(KoreNationRequest request, CancellationToken ct = default)
    {
        _logger.LogError("PRODUCTION: ValidateCitizenshipAsync requires real KoreNation citizenship validation service");
        throw new InvalidOperationException($"Citizenship validation requires real KoreNation citizenship validation service. No Guid.NewGuid() citizenship ID generation or hardcoded citizenship status allowed in production. KoreId: {request.KoreId}");
    }

    public Task<KoreNationResponse> RegisterCitizenAsync(KoreNationRequest request, CancellationToken ct = default)
    {
        _logger.LogError("PRODUCTION: RegisterCitizenAsync requires real KoreNation citizen registration service");
        throw new InvalidOperationException($"Citizen registration requires real KoreNation citizen registration service. No Guid.NewGuid() citizenship ID generation or hardcoded citizenship status allowed in production. KoreId: {request.KoreId}");
    }
}
