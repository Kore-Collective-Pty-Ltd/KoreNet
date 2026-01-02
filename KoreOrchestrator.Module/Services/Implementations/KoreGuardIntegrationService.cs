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
        _logger.LogError("PRODUCTION: ValidateSecurityAsync requires real KoreGuard security validation service");
        throw new InvalidOperationException($"Security validation requires real KoreGuard security validation service. No Guid.NewGuid() security ID generation or hardcoded security scores allowed in production. KoreId: {request.KoreId}");
    }

    public Task<KoreGuardResponse> DetectThreatsAsync(KoreGuardRequest request, CancellationToken ct = default)
    {
        _logger.LogError("PRODUCTION: DetectThreatsAsync requires real KoreGuard threat detection service");
        throw new InvalidOperationException($"Threat detection requires real KoreGuard threat detection service. No Guid.NewGuid() security ID generation or hardcoded threat levels allowed in production. KoreId: {request.KoreId}");
    }
}
