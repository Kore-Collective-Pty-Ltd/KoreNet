using KoreOrchestrator.Module.Models;
using Microsoft.Extensions.Logging;

namespace KoreOrchestrator.Module.Services.Implementations;

public class KESFIntegrationService : FabricIntegrationBase, IKESFIntegrationService
{
    public KESFIntegrationService(
        IConfiguration configuration,
        ILogger<KESFIntegrationService> logger)
        : base(
            "KESF",
            configuration["Fabric:GrpcEndpoint"] ?? "https://fabric.korenet.com:443",
            configuration["ServiceBus:Endpoint"] ?? "korenet-servicebus.servicebus.windows.net",
            configuration["Redis:ConnectionString"] ?? "redis:6379",
            logger)
    {
    }

    public Task<KESFResponse> ProcessKESFTransactionAsync(KESFRequest request, CancellationToken ct = default)
    {
        _logger.LogError("PRODUCTION: ProcessKESFTransactionAsync requires real KESF transaction service integration");
        throw new InvalidOperationException($"KESF transaction processing requires real KESF transaction service integration. No Guid.NewGuid() transaction ID generation allowed in production. KoreId: {request.KoreId}");
    }

    public Task<KESFResponse> ValidateKESFComplianceAsync(KESFRequest request, CancellationToken ct = default)
    {
        _logger.LogError("PRODUCTION: ValidateKESFComplianceAsync requires real KESF compliance service integration");
        throw new InvalidOperationException($"KESF compliance validation requires real KESF compliance service integration. No Guid.NewGuid() transaction ID generation allowed in production. KoreId: {request.KoreId}");
    }
}
