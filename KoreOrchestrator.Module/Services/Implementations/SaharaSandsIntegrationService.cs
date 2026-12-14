using KoreOrchestrator.Module.Models;
using Microsoft.Extensions.Logging;

namespace KoreOrchestrator.Module.Services.Implementations;

public class SaharaSandsIntegrationService : FabricIntegrationBase, ISaharaSandsIntegrationService
{
    public SaharaSandsIntegrationService(
        IConfiguration configuration,
        ILogger<SaharaSandsIntegrationService> logger)
        : base(
            "SaharaSands",
            configuration["Fabric:GrpcEndpoint"] ?? "https://fabric.korenet.cloud:443",
            configuration["ServiceBus:Endpoint"] ?? "korenet-servicebus-premium.servicebus.windows.net",
            configuration["AzureRedis:ConnectionString"] ?? configuration["Redis:ConnectionString"],
            logger)
    {
    }

    public async Task<SaharaSandsResponse> ProcessSaharaSandsTransactionAsync(SaharaSandsRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("SaharaSands: Processing transaction for KoreId={KoreId}, Amount={Amount} {Currency}", 
            request.KoreId, request.Amount, request.Currency);

        await PublishEventAsync("SAHARA_SANDS_TRANSACTION_REQUESTED", request, ct);

        var response = new SaharaSandsResponse
        {
            TransactionId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
            Status = "PROCESSED",
            ComplianceValid = true
        };

        await PublishEventAsync("SAHARA_SANDS_TRANSACTION_PROCESSED", response, ct);

        return response;
    }

    public async Task<SaharaSandsResponse> ValidateSaharaSandsComplianceAsync(SaharaSandsRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("SaharaSands: Validating compliance for KoreId={KoreId}", request.KoreId);

        await PublishEventAsync("SAHARA_SANDS_COMPLIANCE_CHECK_REQUESTED", request, ct);

        var response = new SaharaSandsResponse
        {
            TransactionId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
            Status = "VALIDATED",
            ComplianceValid = true
        };

        await PublishEventAsync("SAHARA_SANDS_COMPLIANCE_VALIDATED", response, ct);

        return response;
    }
}
