using Microsoft.Extensions.Logging;
using System.Text.Json;

namespace Escrow.Module.Services;

public class KorePulseIntegrationService : IKorePulseIntegration
{
    private readonly ILogger<KorePulseIntegrationService> _logger;
    private readonly HttpClient _httpClient;

    public KorePulseIntegrationService(ILogger<KorePulseIntegrationService> logger, IHttpClientFactory httpClientFactory)
    {
        _logger = logger;
        _httpClient = httpClientFactory.CreateClient("KorePulse");
    }

    public async Task StartMonitoringAsync(PulseMonitoringRequest request)
    {
        try
        {
            var korePulseEndpoint = Environment.GetEnvironmentVariable("KOREPULSE_API_ENDPOINT") 
                ?? "https://pulse.korenet.cloud/api/v1";
            
            var monitoringPayload = new
            {
                orchestrationId = request.OrchestrationId,
                koreId = request.KoreID,
                monitoringLevel = request.MonitoringLevel,
                metrics = request.Metrics,
                startTime = DateTime.UtcNow,
                realTimeAlerts = true,
                comprehensiveLogging = true
            };

            _logger.LogInformation("Starting KorePulse monitoring for {OrchestrationId} with level {Level}",
                request.OrchestrationId, request.MonitoringLevel);

            // PRODUCTION: Real KorePulse API call
            var content = new StringContent(
                JsonSerializer.Serialize(monitoringPayload),
                System.Text.Encoding.UTF8,
                "application/json");
            
            var response = await _httpClient.PostAsync($"{korePulseEndpoint}/monitoring/start", content);
            
            if (!response.IsSuccessStatusCode)
            {
                _logger.LogWarning("KorePulse API returned non-success: {StatusCode}", response.StatusCode);
            }
            else
            {
                _logger.LogInformation("KorePulse monitoring started successfully for {OrchestrationId}", 
                    request.OrchestrationId);
            }
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to start KorePulse monitoring");
            throw;
        }
    }
}
