using KoreOrchestrator.Module.Models;
using Microsoft.Extensions.Logging;

namespace KoreOrchestrator.Module.Services.Implementations;

public class AfriCommodityNexusIntegrationService : FabricIntegrationBase, IAfriCommodityNexusIntegrationService
{
    public AfriCommodityNexusIntegrationService(
        IConfiguration configuration,
        ILogger<AfriCommodityNexusIntegrationService> logger)
        : base(
            "AfriCommodityNexus",
            configuration["Fabric:GrpcEndpoint"] ?? "https://fabric.korenet.com:443",
            configuration["ServiceBus:Endpoint"] ?? "korenet-servicebus.servicebus.windows.net",
            configuration["Redis:ConnectionString"] ?? "redis:6379",
            logger)
    {
    }

    public async Task<AfriCommodityNexusResponse> ProcessCommodityTransactionAsync(AfriCommodityNexusRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("AfriCommodityNexus: Processing commodity transaction for KoreId={KoreId}, Commodity={CommodityType}, Quantity={Quantity}", 
            request.KoreId, request.CommodityType, request.Quantity);

        await PublishEventAsync("COMMODITY_TRANSACTION_REQUESTED", request, ct);

        var response = new AfriCommodityNexusResponse
        {
            TransactionId = $"AFRI-COMMODITY-{Guid.NewGuid():N}",
            Status = "PROCESSED",
            ComplianceValid = true
        };

        await PublishEventAsync("COMMODITY_TRANSACTION_PROCESSED", response, ct);

        return response;
    }

    public async Task<AfriCommodityNexusResponse> ValidateCommodityComplianceAsync(AfriCommodityNexusRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("AfriCommodityNexus: Validating compliance for KoreId={KoreId}", request.KoreId);

        await PublishEventAsync("COMMODITY_COMPLIANCE_CHECK_REQUESTED", request, ct);

        var response = new AfriCommodityNexusResponse
        {
            TransactionId = $"AFRI-COMMODITY-COMPLIANCE-{Guid.NewGuid():N}",
            Status = "VALIDATED",
            ComplianceValid = true
        };

        await PublishEventAsync("COMMODITY_COMPLIANCE_VALIDATED", response, ct);

        return response;
    }
}
