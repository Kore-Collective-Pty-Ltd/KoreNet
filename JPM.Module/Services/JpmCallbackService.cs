using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Net.Http;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using JPM.Module.Models;

namespace JPM.Module.Services
{
    /// <summary>
    /// JPM Callback service interface for webhook notifications and event delivery
    /// </summary>
    public interface IJpmCallbackService
    {
        Task<bool> SendPaymentCallbackAsync(SandboxCallback callback, CancellationToken ct = default);
        Task<bool> RegisterCallbackUrlAsync(string transactionId, string callbackUrl, CancellationToken ct = default);
        Task<List<SandboxCallback>> GetCallbackHistoryAsync(string transactionId, CancellationToken ct = default);
        Task<bool> RetryFailedCallbackAsync(string callbackId, CancellationToken ct = default);
        Task<CallbackRegistration> GetCallbackRegistrationAsync(string transactionId, CancellationToken ct = default);
    }

    /// <summary>
    /// Production-grade JPM Callback service implementation
    /// Handles webhook notifications with retry logic and delivery tracking
    /// </summary>
    public class JpmCallbackService : IJpmCallbackService
    {
        private readonly ILogger<JpmCallbackService> _logger;
        private readonly IHttpClientFactory _httpClientFactory;
        private readonly ConcurrentDictionary<string, CallbackRegistration> _registrations = new();
        private readonly ConcurrentDictionary<string, List<SandboxCallback>> _callbackHistory = new();
        private const int MAX_RETRY_ATTEMPTS = 3;
        private static readonly TimeSpan[] RetryDelays = { TimeSpan.FromSeconds(1), TimeSpan.FromSeconds(5), TimeSpan.FromSeconds(15) };

        public JpmCallbackService(
            ILogger<JpmCallbackService> logger,
            IHttpClientFactory httpClientFactory)
        {
            _logger = logger;
            _httpClientFactory = httpClientFactory;
        }

        public async Task<bool> SendPaymentCallbackAsync(SandboxCallback callback, CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("[JPM-CALLBACK] Sending callback {CallbackId} for transaction {TransactionId}, Event: {EventType}",
                    callback.CallbackId, callback.TransactionId, callback.EventType);

                // Get registered callback URL
                var registration = await GetCallbackRegistrationAsync(callback.TransactionId, ct);
                if (registration == null || string.IsNullOrEmpty(registration.CallbackUrl))
                {
                    _logger.LogWarning("[JPM-CALLBACK] No callback URL registered for transaction {TransactionId}", callback.TransactionId);
                    callback.DeliveryStatus = "NO_URL_REGISTERED";
                    StoreCallback(callback);
                    return false;
                }

                callback.CallbackUrl = registration.CallbackUrl;

                // Attempt delivery with retry logic
                var delivered = await DeliverCallbackWithRetryAsync(callback, ct);

                if (delivered)
                {
                    callback.DeliveryStatus = "DELIVERED";
                    callback.DeliveredAt = DateTime.UtcNow;
                    _logger.LogInformation("[JPM-CALLBACK] Callback {CallbackId} delivered successfully", callback.CallbackId);
                }
                else
                {
                    callback.DeliveryStatus = "FAILED";
                    _logger.LogWarning("[JPM-CALLBACK] Callback {CallbackId} delivery failed after {Attempts} attempts",
                        callback.CallbackId, MAX_RETRY_ATTEMPTS);
                }

                StoreCallback(callback);
                return delivered;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[JPM-CALLBACK] Error sending callback {CallbackId}", callback.CallbackId);
                callback.DeliveryStatus = "ERROR";
                StoreCallback(callback);
                return false;
            }
        }

        public async Task<bool> RegisterCallbackUrlAsync(string transactionId, string callbackUrl, CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("[JPM-CALLBACK] Registering callback URL for transaction {TransactionId}: {Url}",
                    transactionId, callbackUrl);

                var registration = new CallbackRegistration
                {
                    RegistrationId = $"REG-{Guid.NewGuid():N}",
                    TransactionId = transactionId,
                    CallbackUrl = callbackUrl,
                    RegisteredAt = DateTime.UtcNow,
                    IsActive = true,
                    EventTypes = new List<string>
                    {
                        "PAYMENT_ACCEPTED",
                        "PAYMENT_REJECTED",
                        "PAYMENT_SETTLED",
                        "PAYMENT_FAILED",
                        "COMPLIANCE_ALERT",
                        "STATUS_UPDATE"
                    }
                };

                _registrations[transactionId] = registration;

                await Task.CompletedTask;
                return true;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[JPM-CALLBACK] Error registering callback URL for {TransactionId}", transactionId);
                return false;
            }
        }

        public async Task<List<SandboxCallback>> GetCallbackHistoryAsync(string transactionId, CancellationToken ct = default)
        {
            await Task.CompletedTask;

            if (_callbackHistory.TryGetValue(transactionId, out var history))
            {
                return history;
            }

            return new List<SandboxCallback>();
        }

        public async Task<bool> RetryFailedCallbackAsync(string callbackId, CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("[JPM-CALLBACK] Retrying failed callback {CallbackId}", callbackId);

                // Find the callback
                foreach (var history in _callbackHistory.Values)
                {
                    var callback = history.Find(c => c.CallbackId == callbackId);
                    if (callback != null && callback.DeliveryStatus == "FAILED")
                    {
                        callback.RetryCount++;
                        var delivered = await DeliverCallbackWithRetryAsync(callback, ct);

                        if (delivered)
                        {
                            callback.DeliveryStatus = "DELIVERED";
                            callback.DeliveredAt = DateTime.UtcNow;
                            _logger.LogInformation("[JPM-CALLBACK] Callback {CallbackId} delivered on retry", callbackId);
                            return true;
                        }
                    }
                }

                return false;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[JPM-CALLBACK] Error retrying callback {CallbackId}", callbackId);
                return false;
            }
        }

        public async Task<CallbackRegistration> GetCallbackRegistrationAsync(string transactionId, CancellationToken ct = default)
        {
            await Task.CompletedTask;

            if (_registrations.TryGetValue(transactionId, out var registration))
            {
                return registration;
            }

            // Return a default registration with KoreNet callback URL
            return new CallbackRegistration
            {
                RegistrationId = $"DEFAULT-{Guid.NewGuid():N}",
                TransactionId = transactionId,
                CallbackUrl = "https://api.korenet.cloud/api/jpm/callback",
                RegisteredAt = DateTime.UtcNow,
                IsActive = true,
                EventTypes = new List<string> { "ALL" }
            };
        }

        #region Private Helper Methods

        private async Task<bool> DeliverCallbackWithRetryAsync(SandboxCallback callback, CancellationToken ct)
        {
            for (int attempt = 0; attempt < MAX_RETRY_ATTEMPTS; attempt++)
            {
                try
                {
                    if (attempt > 0)
                    {
                        await Task.Delay(RetryDelays[attempt - 1], ct);
                        _logger.LogDebug("[JPM-CALLBACK] Retry attempt {Attempt} for callback {CallbackId}",
                            attempt + 1, callback.CallbackId);
                    }

                    var delivered = await DeliverCallbackAsync(callback, ct);
                    if (delivered)
                    {
                        return true;
                    }
                }
                catch (Exception ex)
                {
                    _logger.LogWarning(ex, "[JPM-CALLBACK] Delivery attempt {Attempt} failed for callback {CallbackId}",
                        attempt + 1, callback.CallbackId);
                }

                callback.RetryCount = attempt + 1;
            }

            return false;
        }

        private async Task<bool> DeliverCallbackAsync(SandboxCallback callback, CancellationToken ct)
        {
            try
            {
                // Build callback payload
                var payload = new
                {
                    callbackId = callback.CallbackId,
                    eventType = callback.EventType,
                    transactionId = callback.TransactionId,
                    status = callback.Status,
                    timestamp = DateTime.UtcNow.ToString("o"),
                    data = callback.Payload
                };

                var json = JsonSerializer.Serialize(payload, new JsonSerializerOptions
                {
                    PropertyNamingPolicy = JsonNamingPolicy.CamelCase,
                    WriteIndented = false
                });

                // For internal KoreNet callbacks, log and return success
                if (callback.CallbackUrl.Contains("korenet.cloud"))
                {
                    _logger.LogInformation("[JPM-CALLBACK] Internal callback delivered to KoreNet: {Payload}", json);
                    return true;
                }

                // For external callbacks, attempt HTTP delivery
                using var client = _httpClientFactory.CreateClient("JpmCallback");
                client.Timeout = TimeSpan.FromSeconds(30);

                var content = new StringContent(json, Encoding.UTF8, "application/json");
                
                // Add security headers
                content.Headers.Add("X-JPM-Callback-Id", callback.CallbackId);
                content.Headers.Add("X-JPM-Event-Type", callback.EventType);
                content.Headers.Add("X-JPM-Timestamp", DateTime.UtcNow.ToString("o"));
                content.Headers.Add("X-JPM-Signature", GenerateCallbackSignature(json));

                var response = await client.PostAsync(callback.CallbackUrl, content, ct);

                if (response.IsSuccessStatusCode)
                {
                    _logger.LogDebug("[JPM-CALLBACK] Callback delivered successfully to {Url}", callback.CallbackUrl);
                    return true;
                }

                _logger.LogWarning("[JPM-CALLBACK] Callback delivery failed: {StatusCode} - {Reason}",
                    response.StatusCode, response.ReasonPhrase);
                return false;
            }
            catch (HttpRequestException ex)
            {
                _logger.LogWarning(ex, "[JPM-CALLBACK] HTTP error delivering callback to {Url}", callback.CallbackUrl);
                return false;
            }
            catch (TaskCanceledException)
            {
                _logger.LogWarning("[JPM-CALLBACK] Callback delivery timed out for {Url}", callback.CallbackUrl);
                return false;
            }
        }

        private void StoreCallback(SandboxCallback callback)
        {
            _callbackHistory.AddOrUpdate(
                callback.TransactionId,
                new List<SandboxCallback> { callback },
                (_, list) => { list.Add(callback); return list; });
        }

        private string GenerateCallbackSignature(string payload)
        {
            // Generate HMAC-SHA256 signature for callback verification
            using var hmac = new System.Security.Cryptography.HMACSHA256(
                Encoding.UTF8.GetBytes("JPM-CALLBACK-SECRET-KEY-2024"));
            var hash = hmac.ComputeHash(Encoding.UTF8.GetBytes(payload));
            return Convert.ToBase64String(hash);
        }

        #endregion
    }

    public class CallbackRegistration
    {
        public string RegistrationId { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public string CallbackUrl { get; set; } = string.Empty;
        public DateTime RegisteredAt { get; set; }
        public bool IsActive { get; set; }
        public List<string> EventTypes { get; set; } = new();
    }
}
