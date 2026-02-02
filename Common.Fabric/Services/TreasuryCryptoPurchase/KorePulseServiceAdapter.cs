using System;
using System.Net.Http;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using System.Security.Cryptography;

namespace Common.Fabric.Services.TreasuryCryptoPurchase
{
    public class KorePulseServiceAdapter : IKorePulseService
    {
        private readonly ILogger<KorePulseServiceAdapter> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly ILickSigner _lickSigner;
        private readonly HttpClient _httpClient;
        private readonly string _korePulseApiBaseUrl;

        public KorePulseServiceAdapter(
            ILogger<KorePulseServiceAdapter> logger,
            IAuditTrail auditTrail,
            ILickSigner lickSigner,
            IConfiguration configuration,
            IHttpClientFactory httpClientFactory)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _lickSigner = lickSigner;
            _httpClient = httpClientFactory.CreateClient("KorePulse");
            _korePulseApiBaseUrl = configuration["KorePulse:ApiBaseUrl"]
                ?? "https://pulse.korenet.cloud/api/v1";
        }

        public async Task EmitEventAsync(string eventType, object payload, CancellationToken ct = default)
        {
            await EmitEventAsync(eventType, null, payload, ct);
        }

        public async Task EmitEventAsync(string eventType, string? correlationId, object payload, CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation(
                    "KorePulse: Emitting event {EventType} for {CorrelationId}",
                    eventType, correlationId ?? "N/A");

                var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
                var eventPayload = new
                {
                    eventType,
                    correlationId,
                    payload,
                    timestamp,
                    source = "TreasuryCryptoPurchase",
                    version = "7.7.7"
                };

                var jsonPayload = JsonSerializer.Serialize(eventPayload, new JsonSerializerOptions
                {
                    PropertyNamingPolicy = JsonNamingPolicy.CamelCase,
                    WriteIndented = false
                });

                var httpRequest = new HttpRequestMessage(HttpMethod.Post, $"{_korePulseApiBaseUrl}/events");
                httpRequest.Headers.Add("X-LICK-TS", timestamp.ToString());
                httpRequest.Headers.Add("X-LICK-SIG", _lickSigner.Sign(jsonPayload, timestamp));
                httpRequest.Headers.Add("X-Sentinel-Trace", $"PULSE-{correlationId ?? new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")}");
                httpRequest.Content = new StringContent(jsonPayload, Encoding.UTF8, "application/json");

                var response = await _httpClient.SendAsync(httpRequest, ct);

                if (!response.IsSuccessStatusCode)
                {
                    _logger.LogWarning(
                        "KorePulse: Failed to emit event {EventType}: {StatusCode}",
                        eventType, response.StatusCode);
                }

                await _auditTrail.LogAsync($"KorePulse.{eventType}", new
                {
                    correlationId,
                    eventType,
                    timestamp,
                    success = response.IsSuccessStatusCode
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "KorePulse: Error emitting event {EventType}", eventType);

                await _auditTrail.LogAsync($"KorePulse.{eventType}.Error", new
                {
                    correlationId,
                    eventType,
                    error = ex.Message
                });
            }
        }
    }
}
