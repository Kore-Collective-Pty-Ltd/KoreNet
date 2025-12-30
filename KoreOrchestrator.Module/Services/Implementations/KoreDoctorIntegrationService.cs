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

    public async Task<KoreDoctorResponse> DiagnoseSystemAsync(KoreDoctorRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("KoreDoctor: Diagnosing system for Type={DiagnosticType}", request.DiagnosticType);

        await PublishEventAsync("KOREDOCTOR_DIAGNOSTIC_STARTED", request, ct);

        var response = new KoreDoctorResponse
        {
            DiagnosticId = $"KOREDOCTOR-{Guid.NewGuid():N}",
            Status = "DIAGNOSED",
            HealthStatus = "HEALTHY",
            Issues = new List<string>(),
            Recommendations = new List<string> { "System operating normally" }
        };

        await PublishEventAsync("KOREDOCTOR_DIAGNOSTIC_COMPLETED", response, ct);

        return response;
    }

    public async Task<KoreDoctorResponse> HealSystemAsync(KoreDoctorRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("KoreDoctor: Healing system for correlation {CorrelationId}", request.CorrelationId);

        await PublishEventAsync("KOREDOCTOR_HEALING_STARTED", request, ct);

        var response = new KoreDoctorResponse
        {
            DiagnosticId = $"KOREDOCTOR-HEAL-{Guid.NewGuid():N}",
            Status = "HEALED",
            HealthStatus = "HEALTHY",
            Issues = new List<string>(),
            Recommendations = new List<string> { "System restored to optimal state" }
        };

        await PublishEventAsync("KOREDOCTOR_HEALING_COMPLETED", response, ct);

        return response;
    }
}
