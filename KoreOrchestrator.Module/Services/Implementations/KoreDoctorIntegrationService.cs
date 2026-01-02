using KoreOrchestrator.Module.Models;
using Microsoft.Extensions.Logging;

namespace KoreOrchestrator.Module.Services.Implementations;

public class KoreDoctorIntegrationService : FabricIntegrationBase, IKoreDoctorIntegrationService
{
    public KoreDoctorIntegrationService(
        IConfiguration configuration,
        ILogger<KoreDoctorIntegrationService> logger)
        : base(
            "KoreDoctor",
            configuration["Fabric:GrpcEndpoint"] ?? "https://fabric.korenet.com:443",
            configuration["ServiceBus:Endpoint"] ?? "korenet-servicebus.servicebus.windows.net",
            configuration["Redis:ConnectionString"] ?? "redis:6379",
            logger)
    {
    }

    public Task<KoreDoctorResponse> DiagnoseSystemAsync(KoreDoctorRequest request, CancellationToken ct = default)
    {
        _logger.LogError("PRODUCTION: DiagnoseSystemAsync requires real KoreDoctor diagnostic service");
        throw new InvalidOperationException($"System diagnosis requires real KoreDoctor diagnostic service. No Guid.NewGuid() diagnostic ID generation or hardcoded health status allowed in production. DiagnosticType: {request.DiagnosticType}");
    }

    public Task<KoreDoctorResponse> HealSystemAsync(KoreDoctorRequest request, CancellationToken ct = default)
    {
        _logger.LogError("PRODUCTION: HealSystemAsync requires real KoreDoctor healing service");
        throw new InvalidOperationException($"System healing requires real KoreDoctor healing service. No Guid.NewGuid() diagnostic ID generation or hardcoded health status allowed in production. CorrelationId: {request.CorrelationId}");
    }
}
