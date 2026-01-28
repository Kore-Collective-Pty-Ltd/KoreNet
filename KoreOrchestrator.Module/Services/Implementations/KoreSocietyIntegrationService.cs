using KoreOrchestrator.Module.Models;
using Microsoft.Extensions.Logging;

namespace KoreOrchestrator.Module.Services.Implementations;

public class KoreSocietyIntegrationService : FabricIntegrationBase, IKoreSocietyIntegrationService
{
    public KoreSocietyIntegrationService(
        IConfiguration configuration,
        ILogger<KoreSocietyIntegrationService> logger)
        : base(
            "KoreSociety",
            configuration["Fabric:GrpcEndpoint"] ?? "https://fabric.korenet.com:443",
            configuration["ServiceBus:Endpoint"] ?? "korenet-servicebus.servicebus.windows.net",
            configuration["Redis:ConnectionString"] ?? "redis:6379",
            logger)
    {
    }

    public Task<KoreSocietyResponse> ValidateMembershipAsync(KoreSocietyRequest request, CancellationToken ct = default)
    {
        _logger.LogError("PRODUCTION: ValidateMembershipAsync requires real KoreSociety membership validation service");
        throw new InvalidOperationException($"Membership validation requires real KoreSociety membership validation service. No Guid.NewGuid() membership ID generation or hardcoded membership status allowed in production. KoreId: {request.KoreId}");
    }

    public Task<KoreSocietyResponse> RegisterMemberAsync(KoreSocietyRequest request, CancellationToken ct = default)
    {
        _logger.LogError("PRODUCTION: RegisterMemberAsync requires real KoreSociety member registration service");
        throw new InvalidOperationException($"Member registration requires real KoreSociety member registration service. No Guid.NewGuid() membership ID generation or hardcoded membership status allowed in production. KoreId: {request.KoreId}");
    }
}
