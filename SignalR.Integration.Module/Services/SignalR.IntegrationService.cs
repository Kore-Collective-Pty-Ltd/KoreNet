using Common.Fabric.Audit;
using Common.Fabric.Logging;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using System.Net.Http.Json;

namespace SignalR.Integration.Module.Services;

public class SignalRIntegrationService : ISignalRIntegrationService
{
    private readonly ILogger<SignalRIntegrationService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IStructuredLogger _structuredLogger;
    private readonly IHttpClientFactory _httpClientFactory;
    private readonly IConfiguration _configuration;

    public SignalRIntegrationService(
        ILogger<SignalRIntegrationService> logger,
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
        await _structuredLogger.LogAsync("SignalR.Integration.ProcessAsync", new { request.Operation }, LogLevel.Information);

        // PRODUCTION: forward the operation to the configured Azure SignalR integration backend.
        var endpoint = _configuration["SignalR:IntegrationEndpoint"]
            ?? Environment.GetEnvironmentVariable("SIGNALR_INTEGRATION_ENDPOINT")
            ?? throw new InvalidOperationException("SIGNALR_INTEGRATION_ENDPOINT must be configured for production SignalR integration.");

        try
        {
            var client = _httpClientFactory.CreateClient("SignalRIntegration");
            var response = await client.PostAsJsonAsync(
                $"{endpoint.TrimEnd('/')}/operations",
                new { operation = request.Operation, parameters = request.Parameters },
                cancellationToken);
            response.EnsureSuccessStatusCode();
            var data = await response.Content.ReadFromJsonAsync<Dictionary<string, object>>(cancellationToken: cancellationToken)
                ?? new Dictionary<string, object>();

            await _auditTrail.LogAsync("SignalR.Integration.Operation", new { request.Operation, Success = true });
            return new ServiceResult(true, "Operation completed successfully", data);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing operation {Operation}", request.Operation);
            await _auditTrail.LogAsync("SignalR.Integration.Error", new { request.Operation, Error = ex.Message });
            return new ServiceResult(false, ex.Message, new Dictionary<string, object>());
        }
    }

    public Task<HealthCheckResult> GetHealthAsync()
    {
        return Task.FromResult(new HealthCheckResult(true, "7.7.7", DateTime.UtcNow, 0, 0));
    }
}
