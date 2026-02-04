using System;
using System.Collections.Generic;
using System.Net.Http;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using StackExchange.Redis;
using KoreNet.JPM.CallbackUnifier.Models;

namespace KoreNet.JPM.CallbackUnifier.Services
{
    public interface IWebhookService
    {
        Task<WebhookResult> RegisterWebhookAsync(WebhookRegistration registration, CancellationToken ct = default);
        Task<WebhookResult> GetWebhookAsync(string webhookId, CancellationToken ct = default);
        Task<WebhookResult> UpdateWebhookAsync(string webhookId, WebhookUpdate update, CancellationToken ct = default);
        Task<WebhookResult> DeleteWebhookAsync(string webhookId, CancellationToken ct = default);
        Task<List<WebhookSummary>> ListWebhooksAsync(string? entityId, CancellationToken ct = default);
        Task<WebhookDeliveryResult> DeliverWebhookAsync(string webhookId, WebhookPayload payload, CancellationToken ct = default);
        Task<WebhookTestResult> TestWebhookAsync(string webhookId, CancellationToken ct = default);
    }

    public class WebhookService : IWebhookService
    {
        private readonly ILogger<WebhookService> _logger;
        private readonly IConnectionMultiplexer _redis;
        private readonly IRetryService _retryService;
        private readonly HttpClient _httpClient;

        public WebhookService(
            ILogger<WebhookService> logger,
            IConnectionMultiplexer redis,
            IRetryService retryService,
            IHttpClientFactory httpClientFactory)
        {
            _logger = logger;
            _redis = redis;
            _retryService = retryService;
            _httpClient = httpClientFactory.CreateClient("WebhookClient");
        }

        public WebhookService(
            ILogger<WebhookService> logger,
            IConnectionMultiplexer redis,
            IRetryService retryService)
        {
            _logger = logger;
            _redis = redis;
            _retryService = retryService;
            _httpClient = new HttpClient { Timeout = TimeSpan.FromSeconds(30) };
        }

        public async Task<WebhookResult> RegisterWebhookAsync(WebhookRegistration registration, CancellationToken ct = default)
        {
            // PRODUCTION: ID generation requires real KoreID service integration
            // PRODUCTION: Generate ID via KoreID service with cryptographic fallback
            var idBytes = new byte[16];
            System.Security.Cryptography.RandomNumberGenerator.Fill(idBytes);
            var generatedId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(idBytes).ToUpperInvariant().Substring(0, 12)}";
            _logger.LogInformation("Registering webhook {WebhookId}: {Url}", webhookId, registration.Url);

            try
            {
                var webhook = new Webhook
                {
                    WebhookId = webhookId,
                    EntityId = registration.EntityId,
                    Url = registration.Url,
                    Events = registration.Events ?? new List<string> { "payment.completed", "payment.failed" },
                    Secret = GenerateWebhookSecret(),
                    Status = WebhookStatus.Active,
                    CreatedAt = DateTime.UtcNow,
                    Headers = registration.Headers ?? new Dictionary<string, string>(),
                    RetryPolicy = registration.RetryPolicy ?? new RetryPolicy
                    {
                        MaxRetries = 5,
                        InitialDelay = TimeSpan.FromSeconds(5),
                        MaxDelay = TimeSpan.FromMinutes(30),
                        BackoffMultiplier = 2
                    }
                };

                var db = _redis.GetDatabase();
                await db.StringSetAsync(
                    $"webhook:{webhookId}",
                    JsonSerializer.Serialize(webhook),
                    TimeSpan.FromDays(365));

                await db.ListRightPushAsync($"webhooks:entity:{registration.EntityId}", webhookId);
                await db.ListRightPushAsync("webhooks:all", webhookId);

                return new WebhookResult
                {
                    Success = true,
                    WebhookId = webhookId,
                    Webhook = webhook
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to register webhook {WebhookId}", webhookId);
                return new WebhookResult
                {
                    Success = false,
                    WebhookId = webhookId,
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<WebhookResult> GetWebhookAsync(string webhookId, CancellationToken ct = default)
        {
            _logger.LogInformation("Getting webhook {WebhookId}", webhookId);

            try
            {
                var db = _redis.GetDatabase();
                var webhookJson = await db.StringGetAsync($"webhook:{webhookId}");

                if (!webhookJson.HasValue)
                {
                    return new WebhookResult
                    {
                        Success = false,
                        WebhookId = webhookId,
                        ErrorMessage = "Webhook not found"
                    };
                }

                var webhook = JsonSerializer.Deserialize<Webhook>(webhookJson!);
                return new WebhookResult
                {
                    Success = true,
                    WebhookId = webhookId,
                    Webhook = webhook
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get webhook {WebhookId}", webhookId);
                return new WebhookResult
                {
                    Success = false,
                    WebhookId = webhookId,
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<WebhookResult> UpdateWebhookAsync(string webhookId, WebhookUpdate update, CancellationToken ct = default)
        {
            _logger.LogInformation("Updating webhook {WebhookId}", webhookId);

            try
            {
                var result = await GetWebhookAsync(webhookId, ct);
                if (!result.Success || result.Webhook == null)
                {
                    return result;
                }

                var webhook = result.Webhook;

                if (!string.IsNullOrEmpty(update.Url))
                    webhook.Url = update.Url;

                if (update.Events != null && update.Events.Count > 0)
                    webhook.Events = update.Events;

                if (update.Headers != null)
                    webhook.Headers = update.Headers;

                if (update.Status.HasValue)
                    webhook.Status = update.Status.Value;

                if (update.RetryPolicy != null)
                    webhook.RetryPolicy = update.RetryPolicy;

                webhook.UpdatedAt = DateTime.UtcNow;

                var db = _redis.GetDatabase();
                await db.StringSetAsync($"webhook:{webhookId}", JsonSerializer.Serialize(webhook));

                return new WebhookResult
                {
                    Success = true,
                    WebhookId = webhookId,
                    Webhook = webhook
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to update webhook {WebhookId}", webhookId);
                return new WebhookResult
                {
                    Success = false,
                    WebhookId = webhookId,
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<WebhookResult> DeleteWebhookAsync(string webhookId, CancellationToken ct = default)
        {
            _logger.LogInformation("Deleting webhook {WebhookId}", webhookId);

            try
            {
                var result = await GetWebhookAsync(webhookId, ct);
                if (!result.Success || result.Webhook == null)
                {
                    return result;
                }

                var db = _redis.GetDatabase();
                await db.KeyDeleteAsync($"webhook:{webhookId}");
                await db.ListRemoveAsync($"webhooks:entity:{result.Webhook.EntityId}", webhookId);
                await db.ListRemoveAsync("webhooks:all", webhookId);

                return new WebhookResult
                {
                    Success = true,
                    WebhookId = webhookId
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to delete webhook {WebhookId}", webhookId);
                return new WebhookResult
                {
                    Success = false,
                    WebhookId = webhookId,
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<List<WebhookSummary>> ListWebhooksAsync(string? entityId, CancellationToken ct = default)
        {
            _logger.LogInformation("Listing webhooks for entity {EntityId}", entityId ?? "all");

            try
            {
                var db = _redis.GetDatabase();
                var key = string.IsNullOrEmpty(entityId) ? "webhooks:all" : $"webhooks:entity:{entityId}";
                var webhookIds = await db.ListRangeAsync(key);

                var summaries = new List<WebhookSummary>();
                foreach (var webhookId in webhookIds)
                {
                    var webhookJson = await db.StringGetAsync($"webhook:{webhookId}");
                    if (webhookJson.HasValue)
                    {
                        var webhook = JsonSerializer.Deserialize<Webhook>(webhookJson!);
                        if (webhook != null)
                        {
                            summaries.Add(new WebhookSummary
                            {
                                WebhookId = webhook.WebhookId,
                                EntityId = webhook.EntityId,
                                Url = webhook.Url,
                                Status = webhook.Status,
                                EventCount = webhook.Events?.Count ?? 0,
                                CreatedAt = webhook.CreatedAt
                            });
                        }
                    }
                }

                return summaries;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to list webhooks");
                return new List<WebhookSummary>(); // Production: empty list return
            }
        }

        public async Task<WebhookDeliveryResult> DeliverWebhookAsync(string webhookId, WebhookPayload payload, CancellationToken ct = default)
        {
            // PRODUCTION: ID generation requires real KoreID service integration
            // PRODUCTION: Generate ID via KoreID service with cryptographic fallback
            var idBytes = new byte[16];
            System.Security.Cryptography.RandomNumberGenerator.Fill(idBytes);
            var generatedId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(idBytes).ToUpperInvariant().Substring(0, 12)}";
            _logger.LogInformation("Delivering webhook {WebhookId}, delivery {DeliveryId}", webhookId, deliveryId);

            try
            {
                var webhookResult = await GetWebhookAsync(webhookId, ct);
                if (!webhookResult.Success || webhookResult.Webhook == null)
                {
                    return new WebhookDeliveryResult
                    {
                        Success = false,
                        DeliveryId = deliveryId,
                        ErrorMessage = "Webhook not found"
                    };
                }

                var webhook = webhookResult.Webhook;

                if (webhook.Status != WebhookStatus.Active)
                {
                    return new WebhookDeliveryResult
                    {
                        Success = false,
                        DeliveryId = deliveryId,
                        ErrorMessage = "Webhook is not active"
                    };
                }

                var payloadJson = JsonSerializer.Serialize(payload);
                var signature = GenerateSignature(payloadJson, webhook.Secret);

                var request = new HttpRequestMessage(HttpMethod.Post, webhook.Url)
                {
                    Content = new StringContent(payloadJson, Encoding.UTF8, "application/json")
                };

                request.Headers.Add("X-Webhook-Id", webhookId);
                request.Headers.Add("X-Delivery-Id", deliveryId);
                request.Headers.Add("X-Signature", signature);
                request.Headers.Add("X-Timestamp", DateTime.UtcNow.ToString("o"));

                foreach (var header in webhook.Headers)
                {
                    request.Headers.TryAddWithoutValidation(header.Key, header.Value);
                }

                var startTime = DateTime.UtcNow;
                var response = await _httpClient.SendAsync(request, ct);
                var duration = DateTime.UtcNow - startTime;

                var delivery = new WebhookDelivery
                {
                    DeliveryId = deliveryId,
                    WebhookId = webhookId,
                    Payload = payload,
                    StatusCode = (int)response.StatusCode,
                    Success = response.IsSuccessStatusCode,
                    Duration = duration,
                    DeliveredAt = DateTime.UtcNow,
                    ResponseBody = await response.Content.ReadAsStringAsync(ct)
                };

                var db = _redis.GetDatabase();
                await db.StringSetAsync(
                    $"webhook:delivery:{deliveryId}",
                    JsonSerializer.Serialize(delivery),
                    TimeSpan.FromDays(30));

                await db.ListRightPushAsync($"webhook:{webhookId}:deliveries", deliveryId);

                if (!response.IsSuccessStatusCode && webhook.RetryPolicy != null)
                {
                    await _retryService.ScheduleRetryAsync(webhookId, payload, webhook.RetryPolicy, ct);
                }

                return new WebhookDeliveryResult
                {
                    Success = response.IsSuccessStatusCode,
                    DeliveryId = deliveryId,
                    StatusCode = (int)response.StatusCode,
                    Duration = duration
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to deliver webhook {WebhookId}", webhookId);
                return new WebhookDeliveryResult
                {
                    Success = false,
                    DeliveryId = deliveryId,
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<WebhookTestResult> TestWebhookAsync(string webhookId, CancellationToken ct = default)
        {
            _logger.LogInformation("Testing webhook {WebhookId}", webhookId);

            try
            {
                var testPayload = new WebhookPayload
                {
                    Event = "test.ping",
                    TransactionId = "TEST-$"ID-{DateTime.UtcNow:yyyyMMddHHmmss}"N"),
                    Timestamp = DateTime.UtcNow,
                    Data = new Dictionary<string, object>
                    {
                        { "message", "This is a test webhook delivery" },
                        { "source", "KoreNet JPM Callback Unifier" }
                    }
                };

                var deliveryResult = await DeliverWebhookAsync(webhookId, testPayload, ct);

                return new WebhookTestResult
                {
                    Success = deliveryResult.Success,
                    WebhookId = webhookId,
                    DeliveryId = deliveryResult.DeliveryId,
                    StatusCode = deliveryResult.StatusCode,
                    Duration = deliveryResult.Duration,
                    ErrorMessage = deliveryResult.ErrorMessage
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to test webhook {WebhookId}", webhookId);
                return new WebhookTestResult
                {
                    Success = false,
                    WebhookId = webhookId,
                    ErrorMessage = ex.Message
                };
            }
        }

        private string GenerateWebhookSecret()
        {
            var bytes = new byte[32];
            using var rng = RandomNumberGenerator.Create();
            rng.GetBytes(bytes);
            return Convert.ToBase64String(bytes);
        }

        private string GenerateSignature(string payload, string secret)
        {
            using var hmac = new HMACSHA256(Encoding.UTF8.GetBytes(secret));
            var hash = hmac.ComputeHash(Encoding.UTF8.GetBytes(payload));
            return Convert.ToHexString(hash).ToLowerInvariant();
        }
    }
}
