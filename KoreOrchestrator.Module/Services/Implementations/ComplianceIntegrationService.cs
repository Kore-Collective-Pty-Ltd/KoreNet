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

    public Task<ComplianceResponse> ValidateComplianceAsync(ComplianceRequest request, CancellationToken ct = default)
    {
        _logger.LogError("PRODUCTION: ValidateComplianceAsync requires real compliance service integration");
        throw new InvalidOperationException($"Compliance validation requires real compliance service integration (AML, KYC, SANCTIONS, PEP). No Guid.NewGuid() compliance ID generation or hardcoded risk scores allowed in production. KoreId: {request.KoreId}");
    }

    public Task<ComplianceResponse> PerformAMLCheckAsync(ComplianceRequest request, CancellationToken ct = default)
    {
        _logger.LogError("PRODUCTION: PerformAMLCheckAsync requires real AML screening service integration");
        throw new InvalidOperationException($"AML check requires real AML screening service integration. No Guid.NewGuid() compliance ID generation or hardcoded risk scores allowed in production. KoreId: {request.KoreId}");
    }
}
