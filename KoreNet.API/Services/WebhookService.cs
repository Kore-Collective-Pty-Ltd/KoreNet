using System;
using System.Collections.Generic;
using System.Net.Http;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Caching.Distributed;
using Microsoft.Extensions.Logging;
using global::Common.Fabric.Audit;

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
        private readonly IDistributedCache _cache;

        private static readonly DistributedCacheEntryOptions EndpointTtl =
            new() { AbsoluteExpirationRelativeToNow = TimeSpan.FromDays(30) };
        private const string EndpointIndexKey = "webhook:endpoints:index";
        private static string EndpointKey(string id) => $"webhook:ep:{id}";

        public WebhookService(
            ILogger<WebhookService> logger,
            IHttpClientFactory httpClientFactory,
            IAuditTrail auditTrail,
            IDistributedCache cache)
        {
            _logger = logger;
            _httpClientFactory = httpClientFactory;
            _auditTrail = auditTrail;
            _cache = cache;
        }

        private async Task<List<string>> GetEndpointIdsAsync(CancellationToken ct)
        {
            var raw = await _cache.GetStringAsync(EndpointIndexKey, ct);
            return raw != null ? JsonSerializer.Deserialize<List<string>>(raw) ?? new() : new();
        }

        private async Task SaveEndpointIdsAsync(List<string> ids, CancellationToken ct)
            => await _cache.SetStringAsync(EndpointIndexKey, JsonSerializer.Serialize(ids), EndpointTtl, ct);

        private async Task<WebhookEndpoint?> GetEndpointAsync(string id, CancellationToken ct)
        {
            var raw = await _cache.GetStringAsync(EndpointKey(id), ct);
            return raw != null ? JsonSerializer.Deserialize<WebhookEndpoint>(raw) : null;
        }

        public async Task SendMigrationWebhookAsync(WebhookEvent webhookEvent, CancellationToken ct = default)
        {
            _logger.LogInformation("Sending webhook for event {EventType}, migration {MigrationId}",
                webhookEvent.EventType, webhookEvent.Data.GetValueOrDefault("migrationId"));

            var ids = await GetEndpointIdsAsync(ct);
            foreach (var id in ids)
            {
                var endpoint = await GetEndpointAsync(id, ct);
                if (endpoint == null || !endpoint.IsActive) continue;
                if (!endpoint.Events.Contains("*") && !endpoint.Events.Contains(webhookEvent.EventType)) continue;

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
            var endpointId = $"EP-{DateTime.UtcNow:yyyyMMddHHmmssffff}";

            var endpoint = new WebhookEndpoint
            {
                Id = endpointId,
                Url = url,
                Events = events,
                Secret = secret,
                CreatedAt = DateTime.UtcNow,
                IsActive = true
            };

            await _cache.SetStringAsync(EndpointKey(endpointId), JsonSerializer.Serialize(endpoint), EndpointTtl, ct);

            var ids = await GetEndpointIdsAsync(ct);
            ids.Add(endpointId);
            await SaveEndpointIdsAsync(ids, ct);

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
