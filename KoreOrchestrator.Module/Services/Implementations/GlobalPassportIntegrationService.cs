using KoreOrchestrator.Module.Models;
using Microsoft.Extensions.Logging;

namespace KoreOrchestrator.Module.Services.Implementations;

public class GlobalPassportIntegrationService : FabricIntegrationBase, IGlobalPassportIntegrationService
{
    public GlobalPassportIntegrationService(
        IConfiguration configuration,
        ILogger<GlobalPassportIntegrationService> logger)
        : base(
            "GlobalPassport",
            configuration["Fabric:GrpcEndpoint"] ?? "https://fabric.korenet.cloud:443",
            configuration["ServiceBus:Endpoint"] ?? "korenet-servicebus-premium.servicebus.windows.net",
            configuration["AzureRedis:ConnectionString"] ?? configuration["Redis:ConnectionString"],
            logger)
    {
    }

    public async Task<GlobalPassportResponse> ValidateIdentityAsync(GlobalPassportRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("GlobalPassport: Validating identity for KoreId={KoreId}, Type={IdentityType}", 
            request.KoreId, request.IdentityType);

        await PublishEventAsync("IDENTITY_VALIDATION_REQUESTED", request, ct);

        var response = new GlobalPassportResponse
        {
            PassportId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
            Status = "VALIDATED",
            IsValid = true,
            IssuedAt = DateTime.UtcNow,
            ExpiresAt = DateTime.UtcNow.AddYears(5),
            Metadata = new Dictionary<string, string>
            {
                ["jurisdiction"] = request.Jurisdiction,
                ["identity_type"] = request.IdentityType,
                ["validation_timestamp"] = DateTime.UtcNow.ToString("O")
            }
        };

        await PublishEventAsync("IDENTITY_VALIDATED", response, ct);

        return response;
    }

    public async Task<GlobalPassportResponse> IssuePassportAsync(GlobalPassportRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("GlobalPassport: Issuing passport for KoreId={KoreId}", request.KoreId);

        await PublishEventAsync("PASSPORT_ISSUANCE_REQUESTED", request, ct);

        var response = new GlobalPassportResponse
        {
            PassportId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
            Status = "ISSUED",
            IsValid = true,
            IssuedAt = DateTime.UtcNow,
            ExpiresAt = DateTime.UtcNow.AddYears(10)
        };

        await PublishEventAsync("PASSPORT_ISSUED", response, ct);

        return response;
    }

    public async Task<GlobalPassportResponse> RevokePassportAsync(GlobalPassportRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("GlobalPassport: Revoking passport for KoreId={KoreId}", request.KoreId);

        await PublishEventAsync("PASSPORT_REVOCATION_REQUESTED", request, ct);

        var response = new GlobalPassportResponse
        {
            PassportId = request.CorrelationId,
            Status = "REVOKED",
            IsValid = false,
            IssuedAt = DateTime.UtcNow,
            ExpiresAt = DateTime.UtcNow
        };

        await PublishEventAsync("PASSPORT_REVOKED", response, ct);

        return response;
    }
}
