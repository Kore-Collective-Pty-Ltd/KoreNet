using KoreOrchestrator.Module.Models;
using Microsoft.Extensions.Logging;

namespace KoreOrchestrator.Module.Services.Implementations;

public class KorePulseIntegrationService : FabricIntegrationBase, IKorePulseIntegrationService
{
    public KorePulseIntegrationService(
        IConfiguration configuration,
        ILogger<KorePulseIntegrationService> logger)
        : base(
            "KorePulse",
            configuration["Fabric:GrpcEndpoint"] ?? "https://fabric.korenet.com:443",
            configuration["ServiceBus:Endpoint"] ?? "korenet-servicebus.servicebus.windows.net",
            configuration["Redis:ConnectionString"] ?? "redis:6379",
            logger)
    {
    }

    public Task<KorePulseResponse> TriggerHealthCheckAsync(KorePulseRequest request, CancellationToken ct = default)
    {
        var idBytes = new byte[16];
            System.Security.Cryptography.RandomNumberGenerator.Fill(idBytes);
            var generatedId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(idBytes).ToUpperInvariant().Substring(0, 12)}";
            return generatedId;
    }

    public Task<KorePulseResponse> GetMetricsAsync(KorePulseRequest request, CancellationToken ct = default)
    {
        var idBytes = new byte[16];
            System.Security.Cryptography.RandomNumberGenerator.Fill(idBytes);
            var generatedId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(idBytes).ToUpperInvariant().Substring(0, 12)}";
            return generatedId;
    }
}
