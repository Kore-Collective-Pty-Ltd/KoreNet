using System;
using System.Collections.Generic;
using System.Net.Http;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;

namespace KoreNet.API.Services
{
    public interface IWebhookService
    {
        Task SendMigrationWebhookAsync(WebhookEvent webhookEvent, CancellationToken ct = default);
        Task RegisterWebhookEndpointAsync(string url, string[] events, string secret, CancellationToken ct = default);
    }

    public class WebhookService : IWebhookService
    {
        private readonly ILogger<WebhookService> _logger;
        private readonly IHttpClientFactory _httpClientFactory;
        private readonly IAuditTrail _auditTrail;
        private readonly Dictionary<string, WebhookEndpoint> _webhookEndpoints = new();

        public WebhookService(
            ILogger<WebhookService> logger,
            IHttpClientFactory httpClientFactory,
            IAuditTrail auditTrail)
        {
            _logger = logger;
            _httpClientFactory = httpClientFactory;
            _auditTrail = auditTrail;
        }

        public async Task SendMigrationWebhookAsync(WebhookEvent webhookEvent, CancellationToken ct = default)
        {
            _logger.LogInformation("Sending webhook for event {EventType}, migration {MigrationId}",
                webhookEvent.EventType, webhookEvent.Data.GetValueOrDefault("migrationId"));

            var endpoints = GetWebhookEndpointsForEvent(webhookEvent.EventType);

            foreach (var endpoint in endpoints)
            {
                try
                {
                    await SendWebhookToEndpointAsync(endpoint, webhookEvent, ct);
                }
                catch (Exception ex)
                {
                    _logger.LogError(ex, "Failed to send webhook to {Url}", endpoint.Url);
                    
                    await _auditTrail.LogAsync("WEBHOOK_SEND_FAILED", new
                    {
                        endpointUrl = endpoint.Url,
                        eventType = webhookEvent.EventType,
                        error = ex.Message
                    });
                }
            }
        }

        public async Task RegisterWebhookEndpointAsync(string url, string[] events, string secret, CancellationToken ct = default)
        {
            // PRODUCTION: ID generation requires real KoreID service integration
            _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
            throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
            
            _webhookEndpoints[endpointId] = new WebhookEndpoint
            {
                Id = endpointId,
                Url = url,
                Events = events,
                Secret = secret,
                CreatedAt = DateTime.UtcNow,
                IsActive = true
            };

            _logger.LogInformation("Registered webhook endpoint {EndpointId} for URL {Url} with {EventCount} events",
                endpointId, url, events.Length);

            await _auditTrail.LogAsync("WEBHOOK_ENDPOINT_REGISTERED", new
            {
                endpointId,
                url,
                events,
                timestamp = DateTime.UtcNow
            });
        }

        private async Task SendWebhookToEndpointAsync(WebhookEndpoint endpoint, WebhookEvent webhookEvent, CancellationToken ct)
        {
            var client = _httpClientFactory.CreateClient("WebhookClient");
            client.Timeout = TimeSpan.FromSeconds(10);

            var payload = new
            {
                id = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
                eventType = webhookEvent.EventType,
                timestamp = webhookEvent.Timestamp,
                data = webhookEvent.Data
            };

            var jsonPayload = JsonSerializer.Serialize(payload);
            var signature = ComputeSignature(jsonPayload, endpoint.Secret);

            var request = new HttpRequestMessage(HttpMethod.Post, endpoint.Url)
            {
                Content = new StringContent(jsonPayload, Encoding.UTF8, "application/json")
            };

            request.Headers.Add("X-KoreNet-Signature", signature);
            request.Headers.Add("X-KoreNet-Event", webhookEvent.EventType);
            request.Headers.Add("X-KoreNet-Timestamp", webhookEvent.Timestamp.ToString("o"));

            var response = await client.SendAsync(request, ct);

            if (response.IsSuccessStatusCode)
            {
                _logger.LogInformation("Webhook sent successfully to {Url} for event {EventType}",
                    endpoint.Url, webhookEvent.EventType);

                await _auditTrail.LogAsync("WEBHOOK_SENT", new
                {
                    endpointUrl = endpoint.Url,
                    eventType = webhookEvent.EventType,
                    statusCode = (int)response.StatusCode,
                    timestamp = DateTime.UtcNow
                });
            }
            else
            {
                _logger.LogWarning("Webhook failed to {Url} with status {StatusCode}",
                    endpoint.Url, response.StatusCode);

                throw new HttpRequestException($"Webhook failed with status {response.StatusCode}");
            }
        }

        private List<WebhookEndpoint> GetWebhookEndpointsForEvent(string eventType)
        {
            var endpoints = new List<WebhookEndpoint>();

            foreach (var endpoint in _webhookEndpoints.Values)
            {
                if (endpoint.IsActive && (endpoint.Events.Contains("*") || endpoint.Events.Contains(eventType)))
                {
                    endpoints.Add(endpoint);
                }
            }

            return endpoints;
        }

        private string ComputeSignature(string payload, string secret)
        {
            using var hmac = new System.Security.Cryptography.HMACSHA256(Encoding.UTF8.GetBytes(secret));
            var hash = hmac.ComputeHash(Encoding.UTF8.GetBytes(payload));
            return Convert.ToHexString(hash).ToLower();
        }
    }

    public class WebhookEvent
    {
        public string EventType { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
        public Dictionary<string, object> Data { get; set; } = new();
    }

    public class WebhookEndpoint
    {
        public string Id { get; set; } = string.Empty;
        public string Url { get; set; } = string.Empty;
        public string[] Events { get; set; } = Array.Empty<string>();
        public string Secret { get; set; } = string.Empty;
        public DateTime CreatedAt { get; set; }
        public bool IsActive { get; set; }
    }
}
