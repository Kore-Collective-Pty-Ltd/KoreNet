using KoreOrchestrator.Module.Models;
using Microsoft.Extensions.Logging;

namespace KoreOrchestrator.Module.Services.Implementations;

public class KoreGuardIntegrationService : FabricIntegrationBase, IKoreGuardIntegrationService
{
    public KoreGuardIntegrationService(
        IConfiguration configuration,
        ILogger<KoreGuardIntegrationService> logger)
        : base(
            "KoreGuard",
            configuration["Fabric:GrpcEndpoint"] ?? "https://fabric.korenet.com:443",
            configuration["ServiceBus:Endpoint"] ?? "korenet-servicebus.servicebus.windows.net",
            configuration["Redis:ConnectionString"] ?? "redis:6379",
            logger)
    {
    }

    public Task<KoreGuardResponse> ValidateSecurityAsync(KoreGuardRequest request, CancellationToken ct = default)
    {
        var idBytes = new byte[16];
            System.Security.Cryptography.RandomNumberGenerator.Fill(idBytes);
            var generatedId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(idBytes).ToUpperInvariant().Substring(0, 12)}";
            return generatedId;
    }

    public Task<KoreGuardResponse> DetectThreatsAsync(KoreGuardRequest request, CancellationToken ct = default)
    {
        var idBytes = new byte[16];
            System.Security.Cryptography.RandomNumberGenerator.Fill(idBytes);
            var generatedId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(idBytes).ToUpperInvariant().Substring(0, 12)}";
            return generatedId;
    }
}
