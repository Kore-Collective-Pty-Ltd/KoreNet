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

    public async Task<KESFResponse> ProcessKESFTransactionAsync(KESFRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("KESF: Processing transaction for KoreId={KoreId}", request.KoreId);

        await PublishEventAsync("KESF_TRANSACTION_REQUESTED", request, ct);

        var response = new KESFResponse
        {
            TransactionId = $"KESF-{Guid.NewGuid():N}",
            Status = "PROCESSED",
            Success = true
        };

        await PublishEventAsync("KESF_TRANSACTION_PROCESSED", response, ct);

        return response;
    }

    public async Task<KESFResponse> ValidateKESFComplianceAsync(KESFRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("KESF: Validating compliance for KoreId={KoreId}", request.KoreId);

        await PublishEventAsync("KESF_COMPLIANCE_CHECK_REQUESTED", request, ct);

        var response = new KESFResponse
        {
            TransactionId = $"KESF-COMPLIANCE-{Guid.NewGuid():N}",
            Status = "VALIDATED",
            Success = true
        };

        await PublishEventAsync("KESF_COMPLIANCE_VALIDATED", response, ct);

        return response;
    }
}
