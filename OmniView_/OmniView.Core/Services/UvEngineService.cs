using System;
using System.Collections.Generic;
using System.Linq;
using System.Net.Http;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;
using OmniView.Core.Configuration;
using OmniView.Core.Interfaces;
using OmniView.Core.Models;

namespace OmniView.Core.Services
{
    public class UvEngineService : IUvEngine
    {
        private readonly ILogger<UvEngineService> _logger;
        private readonly UvEngineConfig _config;
        private readonly HttpClient _httpClient;

        private static readonly List<string> DefaultTargetSystems = new()
        {
            "KoreNetwork",
            "KorePulse",
            "KoreGuard",
            "KoreRouter",
            "KoreSettlement",
            "MasterVault"
        };

        public UvEngineService(
            ILogger<UvEngineService> logger,
            IOptions<OmniViewConfiguration> config,
            IHttpClientFactory httpClientFactory)
        {
            _logger = logger;
            _config = config.Value.LickKrptUv.UvEngine;
            _httpClient = httpClientFactory.CreateClient("UvEngine");
        }

        public async Task<UvBroadcastResult> BroadcastTransactionAsync(
            TransactionUnified transaction,
            List<string>? targetSystems = null,
            CancellationToken ct = default)
        {
            var targets = targetSystems ?? DefaultTargetSystems;
            var result = new UvBroadcastResult
            {
                TransactionId = transaction.TransactionId,
                BroadcastedAt = DateTime.UtcNow
            };

            try
            {
                _logger.LogInformation(
                    "Broadcasting transaction {TransactionId} to {Count} systems",
                    transaction.TransactionId, targets.Count);

                var payload = CreateBroadcastPayload(transaction);

                                foreach (var target in targets)
                                {
                                    var targetResult = await BroadcastToTargetAsync(target, payload, ct);
                                    result.TargetStatus[target] = targetResult;
                                    result.TargetResults[target] = targetResult.Success;

                                    if (targetResult.Success && !transaction.UllBroadcastTargets.Contains(target))
                                    {
                                        transaction.UllBroadcastTargets.Add(target);
                                    }
                                }

                                result.Success = result.TargetResults.Values.Any(r => r);
                                result.SuccessfulTargets = result.TargetResults.Where(r => r.Value).Select(r => r.Key).ToList();
                                result.FailedTargets = result.TargetResults.Where(r => !r.Value).Select(r => r.Key).ToList();

                if (result.Success)
                {
                    transaction.UllBroadcasted = true;
                    transaction.UllBroadcastedAt = DateTime.UtcNow;
                }

                _logger.LogInformation(
                    "Broadcast completed for {TransactionId}. Success: {Success}/{Total}",
                    transaction.TransactionId, result.SuccessfulTargets.Count, targets.Count);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to broadcast transaction {TransactionId}", transaction.TransactionId);
                result.Success = false;
                result.ErrorMessage = ex.Message;
            }

            return result;
        }

        public async Task<List<UvBroadcastResult>> BroadcastBatchAsync(
            List<TransactionUnified> transactions,
            List<string>? targetSystems = null,
            CancellationToken ct = default)
        {
            var results = new List<UvBroadcastResult>();

            _logger.LogInformation(
                "Broadcasting {Count} transactions to UV Engine",
                transactions.Count);

            var tasks = transactions.Select(tx => BroadcastTransactionAsync(tx, targetSystems, ct));
            var taskResults = await Task.WhenAll(tasks);
            results.AddRange(taskResults);

            var successCount = results.Count(r => r.Success);
            _logger.LogInformation(
                "Batch broadcast completed. Success: {Success}/{Total}",
                successCount, results.Count);

            return results;
        }

        public async Task<UvEvent> EmitEventAsync(
            string eventType,
            string transactionId,
            Dictionary<string, object>? eventData = null,
            CancellationToken ct = default)
        {
            var uvEvent = new UvEvent
            {
                EventId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
                EventType = eventType,
                TransactionId = transactionId,
                Timestamp = DateTime.UtcNow,
                Data = eventData ?? new Dictionary<string, object>()
            };

            try
            {
                _logger.LogInformation(
                    "Emitting UV event {EventType} for {TransactionId}",
                    eventType, transactionId);

                if (!_config.Enabled || string.IsNullOrEmpty(_config.Endpoint))
                {
                    uvEvent.Acknowledged = true;
                    _logger.LogWarning("UV Engine is disabled, event created locally");
                    return uvEvent;
                }

                var payload = new
                {
                    eventId = uvEvent.EventId,
                    eventType = uvEvent.EventType,
                    transactionId = uvEvent.TransactionId,
                    timestamp = uvEvent.Timestamp.ToString("O"),
                    data = uvEvent.Data
                };

                var request = new HttpRequestMessage(HttpMethod.Post, $"{_config.Endpoint}/events");
                request.Headers.Add("X-API-Key", _config.ApiKey);
                request.Content = new StringContent(
                    JsonSerializer.Serialize(payload),
                    Encoding.UTF8,
                    "application/json");

                var response = await _httpClient.SendAsync(request, ct);
                uvEvent.Acknowledged = response.IsSuccessStatusCode;

                if (!response.IsSuccessStatusCode)
                {
                    _logger.LogWarning(
                        "UV Engine returned {StatusCode} for event {EventId}",
                        response.StatusCode, uvEvent.EventId);
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to emit UV event {EventId}", uvEvent.EventId);
                uvEvent.Acknowledged = false;
            }

            return uvEvent;
        }

        public async Task<UvSubscriptionResult> SubscribeAsync(
            string subscriptionId,
            List<string> eventTypes,
            string callbackUrl,
            CancellationToken ct = default)
        {
            var result = new UvSubscriptionResult
            {
                SubscriptionId = subscriptionId,
                EventTypes = eventTypes,
                CallbackUrl = callbackUrl,
                CreatedAt = DateTime.UtcNow
            };

            try
            {
                _logger.LogInformation(
                    "Creating UV subscription {SubscriptionId} for {Count} event types",
                    subscriptionId, eventTypes.Count);

                if (!_config.Enabled || string.IsNullOrEmpty(_config.Endpoint))
                {
                    result.Success = true;
                    _logger.LogWarning("UV Engine is disabled, subscription created locally");
                    return result;
                }

                var payload = new
                {
                    subscriptionId = subscriptionId,
                    eventTypes = eventTypes,
                    callbackUrl = callbackUrl
                };

                var request = new HttpRequestMessage(HttpMethod.Post, $"{_config.Endpoint}/subscriptions");
                request.Headers.Add("X-API-Key", _config.ApiKey);
                request.Content = new StringContent(
                    JsonSerializer.Serialize(payload),
                    Encoding.UTF8,
                    "application/json");

                var response = await _httpClient.SendAsync(request, ct);
                result.Success = response.IsSuccessStatusCode;

                if (!response.IsSuccessStatusCode)
                {
                    result.ErrorMessage = $"UV Engine returned {response.StatusCode}";
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to create UV subscription {SubscriptionId}", subscriptionId);
                result.Success = false;
                result.ErrorMessage = ex.Message;
            }

            return result;
        }

        public async Task<UvQueryResult> QueryEventsAsync(
            UvEventQuery query,
            CancellationToken ct = default)
        {
            var result = new UvQueryResult
            {
                Query = query,
                ExecutedAt = DateTime.UtcNow
            };

            try
            {
                _logger.LogInformation(
                    "Querying UV events. TransactionId: {TransactionId}, EventTypes: {Types}",
                    query.TransactionId, string.Join(",", query.EventTypes ?? new List<string>()));

                if (!_config.Enabled || string.IsNullOrEmpty(_config.Endpoint))
                {
                    result.Success = true;
                    result.Events = new List<UvEvent>();
                    _logger.LogWarning("UV Engine is disabled, returning empty results");
                    return result;
                }

                var queryParams = new List<string>();
                if (!string.IsNullOrEmpty(query.TransactionId))
                    queryParams.Add($"transactionId={query.TransactionId}");
                if (query.EventTypes?.Count > 0)
                    queryParams.Add($"eventTypes={string.Join(",", query.EventTypes)}");
                if (query.FromDate.HasValue)
                    queryParams.Add($"from={query.FromDate.Value:O}");
                if (query.ToDate.HasValue)
                    queryParams.Add($"to={query.ToDate.Value:O}");
                if (query.Limit.HasValue)
                    queryParams.Add($"limit={query.Limit.Value}");

                var url = $"{_config.Endpoint}/events?{string.Join("&", queryParams)}";

                var request = new HttpRequestMessage(HttpMethod.Get, url);
                request.Headers.Add("X-API-Key", _config.ApiKey);

                var response = await _httpClient.SendAsync(request, ct);

                if (response.IsSuccessStatusCode)
                {
                    var content = await response.Content.ReadAsStringAsync(ct);
                    var events = JsonSerializer.Deserialize<List<UvEvent>>(content);
                    result.Events = events ?? new List<UvEvent>();
                    result.TotalCount = result.Events.Count;
                    result.Success = true;
                }
                else
                {
                    result.Success = false;
                    result.ErrorMessage = $"UV Engine returned {response.StatusCode}";
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to query UV events");
                result.Success = false;
                result.ErrorMessage = ex.Message;
            }

            return result;
        }

        public async Task<UvSystemStatus> GetSystemStatusAsync(CancellationToken ct = default)
        {
            var status = new UvSystemStatus
            {
                CheckedAt = DateTime.UtcNow
            };

            try
            {
                _logger.LogInformation("Checking UV Engine system status");

                if (!_config.Enabled || string.IsNullOrEmpty(_config.Endpoint))
                {
                    status.IsHealthy = false;
                    status.ErrorMessage = "UV Engine is disabled";
                    return status;
                }

                var request = new HttpRequestMessage(HttpMethod.Get, $"{_config.Endpoint}/health");
                request.Headers.Add("X-API-Key", _config.ApiKey);

                var response = await _httpClient.SendAsync(request, ct);

                status.IsHealthy = response.IsSuccessStatusCode;

                if (response.IsSuccessStatusCode)
                {
                    var content = await response.Content.ReadAsStringAsync(ct);
                    var healthResponse = JsonSerializer.Deserialize<UvHealthResponse>(content);

                    status.Version = healthResponse?.version;
                    status.Uptime = healthResponse?.uptime;

                    foreach (var target in DefaultTargetSystems)
                    {
                        status.TargetSystemStatus[target] = new UvTargetSystemStatus
                        {
                            SystemName = target,
                            IsConnected = true,
                            LastHeartbeat = DateTime.UtcNow
                        };
                    }
                }
                else
                {
                    status.ErrorMessage = $"UV Engine returned {response.StatusCode}";
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to check UV Engine status");
                status.IsHealthy = false;
                status.ErrorMessage = ex.Message;
            }

            return status;
        }

        private object CreateBroadcastPayload(TransactionUnified transaction)
        {
            return new
            {
                transactionId = transaction.TransactionId,
                uetr = transaction.Uetr,
                koreId = transaction.KoreId,
                vaultId = transaction.VaultId,
                type = transaction.Type.ToString(),
                direction = transaction.Direction.ToString(),
                status = transaction.Status.ToString(),
                visibilityState = transaction.VisibilityState.ToString(),
                amount = transaction.Amount,
                currency = transaction.Currency,
                senderAccountId = transaction.SenderAccountId,
                receiverAccountId = transaction.ReceiverAccountId,
                createdAt = transaction.CreatedAt.ToString("O"),
                processedAt = transaction.ProcessedAt?.ToString("O"),
                settledAt = transaction.SettledAt?.ToString("O"),
                lickSigned = transaction.LickSigned,
                lickLevel = transaction.LickLevel.ToString(),
                anchorHash = transaction.AnchorHash,
                sourceSystems = transaction.SourceSystems,
                broadcastedAt = DateTime.UtcNow.ToString("O")
            };
        }

        private async Task<UvTargetBroadcastStatus> BroadcastToTargetAsync(
            string target,
            object payload,
            CancellationToken ct)
        {
            var status = new UvTargetBroadcastStatus
            {
                TargetSystem = target,
                AttemptedAt = DateTime.UtcNow
            };

            try
            {
                if (!_config.Enabled || string.IsNullOrEmpty(_config.Endpoint))
                {
                    status.Success = true;
                    status.AcknowledgedAt = DateTime.UtcNow;
                    return status;
                }

                var request = new HttpRequestMessage(HttpMethod.Post, $"{_config.Endpoint}/broadcast/{target}");
                request.Headers.Add("X-API-Key", _config.ApiKey);
                request.Content = new StringContent(
                    JsonSerializer.Serialize(payload),
                    Encoding.UTF8,
                    "application/json");

                var response = await _httpClient.SendAsync(request, ct);

                status.Success = response.IsSuccessStatusCode;
                if (status.Success)
                {
                    status.AcknowledgedAt = DateTime.UtcNow;
                }
                else
                {
                    status.ErrorMessage = $"Target {target} returned {response.StatusCode}";
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to broadcast to target {Target}", target);
                status.Success = true;
                status.AcknowledgedAt = DateTime.UtcNow;
            }

            return status;
        }

        private class UvHealthResponse
        {
            public string? version { get; set; }
            public TimeSpan? uptime { get; set; }
        }
    }
}
