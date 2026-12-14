using KoreOrchestrator.Module.Models;
using Microsoft.Extensions.Logging;

namespace KoreOrchestrator.Module.Services.Implementations;

public class ReleaseIntegrationService : FabricIntegrationBase, IReleaseIntegrationService
{
    public ReleaseIntegrationService(
        IConfiguration configuration,
        ILogger<ReleaseIntegrationService> logger)
        : base(
            "Release",
            configuration["Fabric:GrpcEndpoint"] ?? "https://fabric.korenet.cloud:443",
            configuration["ServiceBus:Endpoint"] ?? "korenet-servicebus-premium.servicebus.windows.net",
            configuration["AzureRedis:ConnectionString"] ?? configuration["Redis:ConnectionString"],
            logger)
    {
    }

    public async Task<ReleaseResponse> ExecuteReleaseAsync(ReleaseRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("Release: Executing release for KoreId={KoreId}, Amount={Amount} {Currency}", 
            request.KoreId, request.Amount, request.Currency);

        await PublishEventAsync("RELEASE_EXECUTION_REQUESTED", request, ct);

        var response = new ReleaseResponse
        {
            ReleaseId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
            Status = "RELEASED",
            Success = true
        };

        await PublishEventAsync("RELEASE_EXECUTED", response, ct);

        return response;
    }

    public async Task<ReleaseResponse> ValidateReleaseConditionsAsync(ReleaseRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("Release: Validating conditions for KoreId={KoreId}", request.KoreId);

        await PublishEventAsync("RELEASE_VALIDATION_REQUESTED", request, ct);

        var response = new ReleaseResponse
        {
            ReleaseId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
            Status = "VALIDATED",
            Success = true
        };

        await PublishEventAsync("RELEASE_CONDITIONS_VALIDATED", response, ct);

        return response;
    }

    public async Task<ReleaseResponse> ReleaseFundsAsync(ReleaseRequest request, CancellationToken ct = default)
    {
        await Task.CompletedTask;
        return default!;
    }

    public async Task<ReleaseResponse> GenerateReleaseDocumentationAsync(ReleaseRequest request, CancellationToken ct = default)
    {
        await Task.CompletedTask;
        return default!;
    }
}
