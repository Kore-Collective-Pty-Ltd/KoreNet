using Common.Fabric.Audit;
using Common.Fabric.Logging;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using System.Net.Http.Json;

namespace NvidiaAIFoundry.Integration.Module.Services;

public class NvidiaAIFoundryIntegrationService : INvidiaAIFoundryIntegrationService
{
    private readonly ILogger<NvidiaAIFoundryIntegrationService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IStructuredLogger _structuredLogger;
    private readonly IHttpClientFactory _httpClientFactory;
    private readonly IConfiguration _configuration;

    public NvidiaAIFoundryIntegrationService(
        ILogger<NvidiaAIFoundryIntegrationService> logger,
        IAuditTrail auditTrail,
        IStructuredLogger structuredLogger,
        IHttpClientFactory httpClientFactory,
        IConfiguration configuration)
    {
        _logger = logger;
        _auditTrail = auditTrail;
        _structuredLogger = structuredLogger;
        _httpClientFactory = httpClientFactory;
        _configuration = configuration;
    }

    public async Task<ServiceResult> ProcessAsync(ServiceRequest request, CancellationToken cancellationToken = default)
    {
        await _structuredLogger.LogAsync("NvidiaAIFoundry.Integration.ProcessAsync", new { request.Operation }, LogLevel.Information);

        // PRODUCTION: forward the operation to the configured Nvidia AI Foundry (NIM) integration backend.
        var endpoint = _configuration["NvidiaAIFoundry:IntegrationEndpoint"]
            ?? Environment.GetEnvironmentVariable("NVIDIA_AI_FOUNDRY_INTEGRATION_ENDPOINT")
            ?? throw new InvalidOperationException("NVIDIA_AI_FOUNDRY_INTEGRATION_ENDPOINT must be configured for production Nvidia AI Foundry integration.");

        try
        {
            var client = _httpClientFactory.CreateClient("NvidiaAIFoundryIntegration");
            var response = await client.PostAsJsonAsync(
                $"{endpoint.TrimEnd('/')}/operations",
                new { operation = request.Operation, parameters = request.Parameters },
                cancellationToken);
            response.EnsureSuccessStatusCode();
            var data = await response.Content.ReadFromJsonAsync<Dictionary<string, object>>(cancellationToken: cancellationToken)
                ?? new Dictionary<string, object>();

            await _auditTrail.LogAsync("NvidiaAIFoundry.Integration.Operation", new { request.Operation, Success = true });
            return new ServiceResult(true, "Operation completed successfully", data);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing operation {Operation}", request.Operation);
            await _auditTrail.LogAsync("NvidiaAIFoundry.Integration.Error", new { request.Operation, Error = ex.Message });
            return new ServiceResult(false, ex.Message, new Dictionary<string, object>());
        }
    }

    public Task<HealthCheckResult> GetHealthAsync()
    {
        return Task.FromResult(new HealthCheckResult(true, "7.7.7", DateTime.UtcNow, 0, 0));
    }
}
