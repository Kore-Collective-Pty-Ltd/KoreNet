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
        var idBytes = new byte[16];
            System.Security.Cryptography.RandomNumberGenerator.Fill(idBytes);
            var generatedId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(idBytes).ToUpperInvariant().Substring(0, 12)}";
            return generatedId;
    }

    public Task<KoreNationResponse> RegisterCitizenAsync(KoreNationRequest request, CancellationToken ct = default)
    {
        var idBytes = new byte[16];
            System.Security.Cryptography.RandomNumberGenerator.Fill(idBytes);
            var generatedId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(idBytes).ToUpperInvariant().Substring(0, 12)}";
            return generatedId;
    }
}
