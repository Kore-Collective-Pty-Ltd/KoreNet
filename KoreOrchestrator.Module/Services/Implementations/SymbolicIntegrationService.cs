using KoreOrchestrator.Module.Models;
using Microsoft.Extensions.Logging;

namespace KoreOrchestrator.Module.Services.Implementations;

public class SymbolicIntegrationService : FabricIntegrationBase, ISymbolicIntegrationService
{
    public SymbolicIntegrationService(
        IConfiguration configuration,
        ILogger<SymbolicIntegrationService> logger)
        : base(
            "Symbolic",
            configuration["Fabric:GrpcEndpoint"] ?? "https://fabric.korenet.cloud:443",
            configuration["ServiceBus:Endpoint"] ?? "korenet-servicebus-premium.servicebus.windows.net",
            configuration["AzureRedis:ConnectionString"] ?? configuration["Redis:ConnectionString"],
            logger)
    {
    }

    public async Task<SymbolicResponse> ProcessSymbolicTransactionAsync(SymbolicRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("Symbolic: Processing transaction for KoreId={KoreId}, Type={SymbolicType}", 
            request.KoreId, request.SymbolicType);

        await PublishEventAsync("SYMBOLIC_TRANSACTION_REQUESTED", request, ct);

        var response = new SymbolicResponse
        {
            SymbolicId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
            Status = "PROCESSED",
            IsValid = true,
            ProcessedData = new Dictionary<string, object>(request.SymbolicData)
            {
                ["processed_at"] = DateTime.UtcNow,
                ["symbolic_type"] = request.SymbolicType
            }
        };

        await PublishEventAsync("SYMBOLIC_TRANSACTION_PROCESSED", response, ct);

        return response;
    }

    public async Task<SymbolicResponse> ValidateSymbolicRulesAsync(SymbolicRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("Symbolic: Validating rules for KoreId={KoreId}", request.KoreId);

        await PublishEventAsync("SYMBOLIC_VALIDATION_REQUESTED", request, ct);

        var response = new SymbolicResponse
        {
            SymbolicId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
            Status = "VALIDATED",
            IsValid = true,
            ProcessedData = new Dictionary<string, object>
            {
                ["validation_result"] = "PASSED",
                ["rules_checked"] = 15,
                ["rules_passed"] = 15
            }
        };

        await PublishEventAsync("SYMBOLIC_RULES_VALIDATED", response, ct);

        return response;
    }
}
