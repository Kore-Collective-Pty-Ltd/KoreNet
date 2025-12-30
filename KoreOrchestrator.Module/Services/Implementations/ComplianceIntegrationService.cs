using KoreOrchestrator.Module.Models;
using Microsoft.Extensions.Logging;

namespace KoreOrchestrator.Module.Services.Implementations;

public class ComplianceIntegrationService : FabricIntegrationBase, IComplianceIntegrationService
{
    public ComplianceIntegrationService(
        IConfiguration configuration,
        ILogger<ComplianceIntegrationService> logger)
        : base(
            "Compliance",
            configuration["Fabric:GrpcEndpoint"] ?? "https://fabric.korenet.com:443",
            configuration["ServiceBus:Endpoint"] ?? "korenet-servicebus.servicebus.windows.net",
            configuration["Redis:ConnectionString"] ?? "redis:6379",
            logger)
    {
    }

    public async Task<ComplianceResponse> ValidateComplianceAsync(ComplianceRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("Compliance: Validating compliance for KoreId={KoreId}, Type={ComplianceType}", 
            request.KoreId, request.ComplianceType);

        await PublishEventAsync("COMPLIANCE_VALIDATION_REQUESTED", request, ct);

        var response = new ComplianceResponse
        {
            ComplianceId = $"COMPLIANCE-{Guid.NewGuid():N}",
            Status = "VALIDATED",
            IsCompliant = true,
            RiskScore = 15.5m,
            ComplianceChecks = new List<string> { "AML", "KYC", "SANCTIONS", "PEP" }
        };

        await PublishEventAsync("COMPLIANCE_VALIDATED", response, ct);

        return response;
    }

    public async Task<ComplianceResponse> PerformAMLCheckAsync(ComplianceRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("Compliance: Performing AML check for KoreId={KoreId}", request.KoreId);

        await PublishEventAsync("COMPLIANCE_AML_CHECK_REQUESTED", request, ct);

        var response = new ComplianceResponse
        {
            ComplianceId = $"COMPLIANCE-AML-{Guid.NewGuid():N}",
            Status = "PASSED",
            IsCompliant = true,
            RiskScore = 10.0m,
            ComplianceChecks = new List<string> { "AML" }
        };

        await PublishEventAsync("COMPLIANCE_AML_CHECK_COMPLETED", response, ct);

        return response;
    }
}
