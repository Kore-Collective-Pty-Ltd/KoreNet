using System;
using System.Collections.Generic;
using System.Diagnostics.CodeAnalysis;
using System.Linq;
using System.Net.Http;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Caching.Distributed;
using Microsoft.Extensions.Logging;
using global::Common.Fabric.Audit;

namespace KoreNet.API.Services
{
    public interface IWebhookManagementService
    {
        Task<WebhookDeliveryResult> DeliverWebhookWithRetryAsync(string url, object payload, WebhookDeliveryOptions options, CancellationToken ct = default);
        Task<bool> ValidateWebhookSignatureAsync(string payload, string signature, string secret);
        Task<List<WebhookAttempt>> GetWebhookHistoryAsync(string webhookId, CancellationToken ct = default);
    }

    public class WebhookManagementService : IWebhookManagementService
    {
        private readonly ILogger<WebhookManagementService> _logger;
        private readonly HttpClient _httpClient;
        private readonly IAuditTrail _auditTrail;
        private readonly IDistributedCache _cache;

        private static readonly DistributedCacheEntryOptions HistoryTtl =
            new() { AbsoluteExpirationRelativeToNow = TimeSpan.FromHours(48) };
        private static string HistoryKey(string webhookId) => $"webhook:history:{webhookId}";

        public WebhookManagementService(
            ILogger<WebhookManagementService> logger,
            HttpClient httpClient,
            IAuditTrail auditTrail,
            IDistributedCache cache)
        {
            _logger = logger;
            _httpClient = httpClient;
            _auditTrail = auditTrail;
            _cache = cache;
        }

        [SuppressMessage("Security", "CA2254:Template should be a static expression", Justification = "Using structured logging with parameterized values prevents log injection")]
        public async Task<WebhookDeliveryResult> DeliverWebhookWithRetryAsync(
            string url,
            object payload,
            WebhookDeliveryOptions options,
            CancellationToken ct = default)
        {
            var webhookId = $"WH-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            _logger.LogInformation("Delivering webhook {WebhookId} to {Url} with {MaxRetries} max retries",
                webhookId, MaskUrl(url), options.MaxRetries);

            var attempts = new List<WebhookAttempt>();
            var payloadJson = JsonSerializer.Serialize(payload);

            for (int attempt = 1; attempt <= options.MaxRetries; attempt++)
            {
                try
                {
                    var request = new HttpRequestMessage(HttpMethod.Post, url);
                    request.Content = new StringContent(payloadJson, Encoding.UTF8, "application/json");

                    if (!string.IsNullOrEmpty(options.SignatureSecret))
                    {
                        var signature = GenerateSignature(payloadJson, options.SignatureSecret);
                        request.Headers.Add("X-Webhook-Signature", signature);
                    }

                    request.Headers.Add("X-Webhook-Id", webhookId);
                    request.Headers.Add("X-Webhook-Attempt", attempt.ToString());

                    var response = await _httpClient.SendAsync(request, ct);

                    var attemptResult = new WebhookAttempt
                    {
                        AttemptNumber = attempt,
                        Success = response.IsSuccessStatusCode,
                        StatusCode = (int)response.StatusCode,
                        ResponseTime = DateTime.UtcNow,
                        ErrorMessage = response.IsSuccessStatusCode ? null : await response.Content.ReadAsStringAsync(ct)
                    };

                    attempts.Add(attemptResult);

                    if (response.IsSuccessStatusCode)
                    {
                        await _auditTrail.LogAsync("WEBHOOK_DELIVERED_SUCCESS", new
                        {
                            webhookId,
                            url = MaskUrl(url),
                            attempt,
                            statusCode = (int)response.StatusCode,
                            timestamp = DateTime.UtcNow
                        });

                        return new WebhookDeliveryResult
                        {
                            Success = true,
                            WebhookId = webhookId,
                            TotalAttempts = attempt,
                            Attempts = attempts,
                            DeliveredAt = DateTime.UtcNow
                        };
                    }

                    await _cache.SetStringAsync(HistoryKey(webhookId),
                        JsonSerializer.Serialize(attempts), HistoryTtl);

                    if (attempt < options.MaxRetries)
                    {
                        var delay = CalculateBackoffDelay(attempt, options.BaseDelaySeconds);
                        _logger.LogWarning("Webhook delivery failed (attempt {Attempt}/{MaxRetries}), retrying in {Delay}s",
                            attempt, options.MaxRetries, delay);
                        await Task.Delay(TimeSpan.FromSeconds(delay), ct);
                    }
                }
                catch (Exception ex)
                {
                    _logger.LogError(ex, "Webhook delivery attempt {Attempt} failed", attempt);
                    
                    attempts.Add(new WebhookAttempt
                    {
                        AttemptNumber = attempt,
                        Success = false,
                        StatusCode = 0,
                        ResponseTime = DateTime.UtcNow,
                        ErrorMessage = ex.Message
                    });

                    if (attempt < options.MaxRetries)
                    {
                        var delay = CalculateBackoffDelay(attempt, options.BaseDelaySeconds);
                        await Task.Delay(TimeSpan.FromSeconds(delay), ct);
                    }
                }
            }

            await _auditTrail.LogAsync("WEBHOOK_DELIVERED_FAILED", new
            {
                webhookId,
                url = MaskUrl(url),
                totalAttempts = options.MaxRetries,
                timestamp = DateTime.UtcNow
            });

            await _cache.SetStringAsync(HistoryKey(webhookId),
                JsonSerializer.Serialize(attempts), HistoryTtl);

            return new WebhookDeliveryResult
            {
                Success = false,
                WebhookId = webhookId,
                TotalAttempts = options.MaxRetries,
                Attempts = attempts,
                ErrorMessage = "All webhook delivery attempts failed"
            };
        }

        public async Task<bool> ValidateWebhookSignatureAsync(string payload, string signature, string secret)
        {
            var expectedSignature = GenerateSignature(payload, secret);
            // Constant-time compare — a plain == leaks timing.
            if (string.IsNullOrEmpty(signature) || string.IsNullOrEmpty(expectedSignature))
                return false;
            return System.Security.Cryptography.CryptographicOperations.FixedTimeEquals(
                System.Text.Encoding.ASCII.GetBytes(signature.Trim().ToLowerInvariant()),
                System.Text.Encoding.ASCII.GetBytes(expectedSignature));
        }

        [SuppressMessage("Security", "CA2254:Template should be a static expression", Justification = "Using structured logging with parameterized values prevents log injection")]
        public async Task<List<WebhookAttempt>> GetWebhookHistoryAsync(string webhookId, CancellationToken ct = default)
        {
            _logger.LogInformation("Retrieving webhook history for {WebhookId}", webhookId);
            var raw = await _cache.GetStringAsync(HistoryKey(webhookId));
            if (raw == null) return new List<WebhookAttempt>();
            return JsonSerializer.Deserialize<List<WebhookAttempt>>(raw) ?? new List<WebhookAttempt>();
        }

        private string GenerateSignature(string payload, string secret)
        {
            using var hmac = new HMACSHA256(Encoding.UTF8.GetBytes(secret));
            var hash = hmac.ComputeHash(Encoding.UTF8.GetBytes(payload));
            return Convert.ToHexString(hash).ToLower();
        }

        private int CalculateBackoffDelay(int attempt, int baseDelaySeconds)
        {
            return (int)Math.Pow(2, attempt - 1) * baseDelaySeconds;
        }

        private string MaskUrl(string url)
        {
            if (string.IsNullOrEmpty(url))
            {
                return "***";
            }

            try
            {
                var uri = new Uri(url);
                return $"{uri.Scheme}://{uri.Host}/***";
            }
            catch
            {
                return "***";
            }
        }
    }

    public class WebhookDeliveryOptions
    {
        public int MaxRetries { get; set; } = 3;
        public int BaseDelaySeconds { get; set; } = 2;
        public string? SignatureSecret { get; set; }
        public int TimeoutSeconds { get; set; } = 30;
    }

    public class WebhookDeliveryResult
    {
        public bool Success { get; set; }
        public string WebhookId { get; set; } = string.Empty;
        public int TotalAttempts { get; set; }
        public List<WebhookAttempt> Attempts { get; set; } = new();
        public DateTime? DeliveredAt { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class WebhookAttempt
    {
        public int AttemptNumber { get; set; }
        public bool Success { get; set; }
        public int StatusCode { get; set; }
        public DateTime ResponseTime { get; set; }
        public string? ErrorMessage { get; set; }
    }
}
