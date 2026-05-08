using KoreOrchestrator.Module.Models;
using Microsoft.Extensions.Logging;

namespace KoreOrchestrator.Module.Services.Implementations;

public class RRRIntegrationService : FabricIntegrationBase, IRRRIntegrationService
{
    public RRRIntegrationService(
        IConfiguration configuration,
        ILogger<RRRIntegrationService> logger)
        : base(
            "RRR",
            configuration["Fabric:GrpcEndpoint"] ?? "https://fabric.korenet.cloud:443",
            configuration["ServiceBus:Endpoint"] ?? "korenet-servicebus.servicebus.windows.net",
            configuration["AzureRedis:ConnectionString"] ?? configuration["Redis:ConnectionString"],
            logger)
    {
    }

    public async Task<RRRResponse> ProcessRRRTransactionAsync(RRRRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("RRR: Processing transaction for KoreId={KoreId}, Amount={Amount} {Currency}", 
            request.KoreId, request.Amount, request.Currency);

        await PublishEventAsync("RRR_TRANSACTION_REQUESTED", request, ct);

        var response = new RRRResponse
        {
            TransactionId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
            Status = "PROCESSED",
            ComplianceValid = true
        };

        await PublishEventAsync("RRR_TRANSACTION_PROCESSED", response, ct);

        return response;
    }

    public async Task<RRRResponse> ValidateRRRComplianceAsync(RRRRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("RRR: Validating compliance for KoreId={KoreId}", request.KoreId);

        await PublishEventAsync("RRR_COMPLIANCE_CHECK_REQUESTED", request, ct);

        var response = new RRRResponse
        {
            TransactionId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
            Status = "VALIDATED",
            ComplianceValid = true
        };

        await PublishEventAsync("RRR_COMPLIANCE_VALIDATED", response, ct);

        return response;
    }
}
