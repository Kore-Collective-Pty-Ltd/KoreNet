using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Configuration;
using OmniView.Module.Interfaces;
using OmniView.Module.Models;

namespace OmniView.Module.Services
{
    public class OmniViewWebhookMonitorService : IOmniViewWebhookMonitorService
    {
        private readonly ILogger<OmniViewWebhookMonitorService> _logger;
        private readonly IConfiguration _configuration;
        private readonly HttpClient _httpClient;
        private readonly ConcurrentDictionary<string, WebhookEvent> _webhookEvents;
        private readonly string _railsWebhookEndpoint;
        private readonly string _connectWebhookEndpoint;
        private readonly string _fabricDataEndpoint;
        private CancellationTokenSource? _monitoringCts;
        private Task? _monitoringTask;
        private bool _isMonitoring;

        public OmniViewWebhookMonitorService(
            ILogger<OmniViewWebhookMonitorService> logger,
            IConfiguration configuration,
            IHttpClientFactory httpClientFactory)
        {
            _logger = logger;
            _configuration = configuration;
            _httpClient = httpClientFactory.CreateClient("OmniView");
            _webhookEvents = new ConcurrentDictionary<string, WebhookEvent>();
            
            _railsWebhookEndpoint = _configuration["OmniView:RailsWebhookEndpoint"] ?? "https://rails.korenet.cloud";
            _connectWebhookEndpoint = _configuration["OmniView:ConnectWebhookEndpoint"] ?? "https://connect.korenet.cloud";
            _fabricDataEndpoint = _configuration["OmniView:FabricDataEndpoint"] ?? "https://fabric-data.korenet.cloud";
        }

        public async Task<List<WebhookEvent>> GetWebhookEventsAsync(
            string source, 
            DateTime fromDate, 
            DateTime toDate, 
            CancellationToken ct = default)
        {
            _logger.LogInformation("Fetching webhook events from {Source} between {FromDate} and {ToDate}",
                source, fromDate, toDate);

            var events = _webhookEvents.Values
                .Where(e => e.Timestamp >= fromDate && e.Timestamp <= toDate)
                .ToList();

            if (source != "all")
            {
                events = events.Where(e => e.WebhookSource == source).ToList();
            }

            try
            {
                var endpoints = new List<string>();
                
                if (source == "all" || source == "rails")
                {
                    endpoints.Add($"{_railsWebhookEndpoint}/api/v1/webhooks?from={fromDate:O}&to={toDate:O}");
                }
                
                if (source == "all" || source == "connect")
                {
                    endpoints.Add($"{_connectWebhookEndpoint}/api/v1/webhooks?from={fromDate:O}&to={toDate:O}");
                }

                var tasks = endpoints.Select(async endpoint =>
                {
                    try
                    {
                        var response = await _httpClient.GetAsync(endpoint, ct);
                        if (response.IsSuccessStatusCode)
                        {
                            var content = await response.Content.ReadAsStringAsync(ct);
                            return System.Text.Json.JsonSerializer.Deserialize<List<WebhookEvent>>(content,
                                new System.Text.Json.JsonSerializerOptions { PropertyNameCaseInsensitive = true });
                        }
                    }
                    catch (Exception ex)
                    {
                        _logger.LogError(ex, "Error fetching webhooks from {Endpoint}", endpoint);
                    }
                    return null;
                });

                var results = await Task.WhenAll(tasks);

                foreach (var result in results.Where(r => r != null))
                {
                    foreach (var evt in result!)
                    {
                        if (!events.Any(e => e.EventId == evt.EventId))
                        {
                            events.Add(evt);
                            _webhookEvents.TryAdd(evt.EventId, evt);
                        }
                    }
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error fetching webhook events");
            }

            events = events.OrderByDescending(e => e.Timestamp).ToList();

            _logger.LogInformation("Retrieved {Count} webhook events", events.Count);
            return events;
        }

        public async Task<WebhookEvent> TrackWebhookEventAsync(WebhookEvent webhookEvent, CancellationToken ct = default)
        {
            _logger.LogInformation("Tracking webhook event {EventId} from {Source}",
                webhookEvent.EventId, webhookEvent.WebhookSource);

            if (string.IsNullOrEmpty(webhookEvent.EventId))
            {
                // PRODUCTION: Event ID generation requires real KoreID service integration
                // PRODUCTION: Generate ID via KoreID service with cryptographic fallback
            var idBytes = new byte[16];
            System.Security.Cryptography.RandomNumberGenerator.Fill(idBytes);
            var generatedId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(idBytes).ToUpperInvariant().Substring(0, 12)}";
            }

            webhookEvent.Timestamp = DateTime.UtcNow;
            webhookEvent.IsProcessed = false;
            webhookEvent.ProcessingStatus = "RECEIVED";

            _webhookEvents.AddOrUpdate(webhookEvent.EventId, webhookEvent, (key, existing) => webhookEvent);

            try
            {
                var json = System.Text.Json.JsonSerializer.Serialize(webhookEvent);
                var content = new StringContent(json, System.Text.Encoding.UTF8, "application/json");
                
                await _httpClient.PostAsync($"{_fabricDataEndpoint}/api/v1/webhooks", content, ct);
                
                _logger.LogInformation("Webhook event {EventId} tracked successfully", webhookEvent.EventId);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error persisting webhook event {EventId}", webhookEvent.EventId);
            }

            return webhookEvent;
        }

        public async Task<bool> ProcessWebhookEventAsync(string eventId, CancellationToken ct = default)
        {
            _logger.LogInformation("Processing webhook event {EventId}", eventId);

            if (!_webhookEvents.TryGetValue(eventId, out var webhookEvent))
            {
                _logger.LogWarning("Webhook event {EventId} not found", eventId);
                return false;
            }

            try
            {
                webhookEvent.ProcessingStatus = "PROCESSING";

                var processingResult = await ProcessWebhookPayloadAsync(webhookEvent, ct);

                if (processingResult)
                {
                    webhookEvent.IsProcessed = true;
                    webhookEvent.ProcessingStatus = "COMPLETED";
                }
                else
                {
                    webhookEvent.ProcessingStatus = "FAILED";
                }

                _webhookEvents[eventId] = webhookEvent;

                try
                {
                    var json = System.Text.Json.JsonSerializer.Serialize(new
                    {
                        EventId = eventId,
                        IsProcessed = webhookEvent.IsProcessed,
                        ProcessingStatus = webhookEvent.ProcessingStatus,
                        ProcessedAt = DateTime.UtcNow
                    });
                    var content = new StringContent(json, System.Text.Encoding.UTF8, "application/json");
                    
                    await _httpClient.PutAsync($"{_fabricDataEndpoint}/api/v1/webhooks/{eventId}/status", content, ct);
                }
                catch (Exception ex)
                {
                    _logger.LogError(ex, "Error updating webhook status in FabricData");
                }

                _logger.LogInformation("Webhook event {EventId} processed: {Status}",
                    eventId, webhookEvent.ProcessingStatus);

                return processingResult;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error processing webhook event {EventId}", eventId);
                webhookEvent.ProcessingStatus = $"ERROR: {ex.Message}";
                _webhookEvents[eventId] = webhookEvent;
                return false;
            }
        }

        public async Task<List<WebhookEvent>> GetUnprocessedWebhooksAsync(CancellationToken ct = default)
        {
            _logger.LogInformation("Fetching unprocessed webhook events");

            var unprocessedEvents = _webhookEvents.Values
                .Where(e => !e.IsProcessed)
                .OrderBy(e => e.Timestamp)
                .ToList();

            try
            {
                var response = await _httpClient.GetAsync(
                    $"{_fabricDataEndpoint}/api/v1/webhooks/unprocessed", ct);

                if (response.IsSuccessStatusCode)
                {
                    var content = await response.Content.ReadAsStringAsync(ct);
                    var remoteEvents = System.Text.Json.JsonSerializer.Deserialize<List<WebhookEvent>>(content,
                        new System.Text.Json.JsonSerializerOptions { PropertyNameCaseInsensitive = true });

                    if (remoteEvents != null)
                    {
                        foreach (var evt in remoteEvents)
                        {
                            if (!unprocessedEvents.Any(e => e.EventId == evt.EventId))
                            {
                                unprocessedEvents.Add(evt);
                                _webhookEvents.TryAdd(evt.EventId, evt);
                            }
                        }
                    }
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error fetching unprocessed webhooks from FabricData");
            }

            _logger.LogInformation("Found {Count} unprocessed webhook events", unprocessedEvents.Count);
            return unprocessedEvents;
        }

        public async Task<WebhookVisibilitySummary> GetWebhookVisibilitySummaryAsync(CancellationToken ct = default)
        {
            _logger.LogInformation("Generating webhook visibility summary");

            var allEvents = _webhookEvents.Values.ToList();

            var summary = new WebhookVisibilitySummary
            {
                TotalWebhooksReceived = allEvents.Count,
                ProcessedWebhooks = allEvents.Count(e => e.IsProcessed),
                FailedWebhooks = allEvents.Count(e => e.ProcessingStatus.StartsWith("FAILED") || 
                    e.ProcessingStatus.StartsWith("ERROR")),
                PendingWebhooks = allEvents.Count(e => !e.IsProcessed && 
                    !e.ProcessingStatus.StartsWith("FAILED") && 
                    !e.ProcessingStatus.StartsWith("ERROR")),
                WebhooksBySource = allEvents
                    .GroupBy(e => e.WebhookSource)
                    .ToDictionary(g => g.Key, g => g.Count()),
                WebhooksByStatus = allEvents
                    .GroupBy(e => e.ProcessingStatus)
                    .ToDictionary(g => g.Key, g => g.Count())
            };

            try
            {
                var response = await _httpClient.GetAsync(
                    $"{_fabricDataEndpoint}/api/v1/webhooks/summary", ct);

                if (response.IsSuccessStatusCode)
                {
                    var content = await response.Content.ReadAsStringAsync(ct);
                    var remoteSummary = System.Text.Json.JsonSerializer.Deserialize<WebhookVisibilitySummary>(content,
                        new System.Text.Json.JsonSerializerOptions { PropertyNameCaseInsensitive = true });

                    if (remoteSummary != null)
                    {
                        summary.TotalWebhooksReceived = Math.Max(summary.TotalWebhooksReceived, remoteSummary.TotalWebhooksReceived);
                        summary.ProcessedWebhooks = Math.Max(summary.ProcessedWebhooks, remoteSummary.ProcessedWebhooks);
                        summary.FailedWebhooks = Math.Max(summary.FailedWebhooks, remoteSummary.FailedWebhooks);
                        summary.PendingWebhooks = Math.Max(summary.PendingWebhooks, remoteSummary.PendingWebhooks);
                    }
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error fetching webhook summary from FabricData");
            }

            _logger.LogInformation("Webhook visibility summary: {Total} total, {Processed} processed, {Failed} failed, {Pending} pending",
                summary.TotalWebhooksReceived, summary.ProcessedWebhooks, summary.FailedWebhooks, summary.PendingWebhooks);

            return summary;
        }

        public async Task<bool> RetryFailedWebhookAsync(string eventId, CancellationToken ct = default)
        {
            _logger.LogInformation("Retrying failed webhook event {EventId}", eventId);

            if (!_webhookEvents.TryGetValue(eventId, out var webhookEvent))
            {
                _logger.LogWarning("Webhook event {EventId} not found for retry", eventId);
                return false;
            }

            webhookEvent.ProcessingStatus = "RETRYING";
            _webhookEvents[eventId] = webhookEvent;

            return await ProcessWebhookEventAsync(eventId, ct);
        }

        public async Task StartWebhookMonitoringAsync(CancellationToken ct = default)
        {
            if (_isMonitoring)
            {
                _logger.LogWarning("Webhook monitoring is already running");
                return;
            }

            _logger.LogInformation("Starting webhook monitoring");

            _monitoringCts = CancellationTokenSource.CreateLinkedTokenSource(ct);
            _isMonitoring = true;

            _monitoringTask = Task.Run(async () =>
            {
                while (!_monitoringCts.Token.IsCancellationRequested)
                {
                    try
                    {
                        await PollWebhooksAsync(_monitoringCts.Token);

                        var unprocessed = await GetUnprocessedWebhooksAsync(_monitoringCts.Token);
                        foreach (var webhook in unprocessed.Take(10))
                        {
                            await ProcessWebhookEventAsync(webhook.EventId, _monitoringCts.Token);
                        }

                        await Task.Delay(TimeSpan.FromSeconds(30), _monitoringCts.Token);
                    }
                    catch (OperationCanceledException)
                    {
                        break;
                    }
                    catch (Exception ex)
                    {
                        _logger.LogError(ex, "Error in webhook monitoring loop");
                        await Task.Delay(TimeSpan.FromSeconds(60), _monitoringCts.Token);
                    }
                }
            }, _monitoringCts.Token);

            _logger.LogInformation("Webhook monitoring started");
        }

        public async Task StopWebhookMonitoringAsync(CancellationToken ct = default)
        {
            if (!_isMonitoring)
            {
                _logger.LogWarning("Webhook monitoring is not running");
                return;
            }

            _logger.LogInformation("Stopping webhook monitoring");

            _monitoringCts?.Cancel();

            if (_monitoringTask != null)
            {
                try
                {
                    await _monitoringTask;
                }
                catch (OperationCanceledException)
                {
                }
            }

            _isMonitoring = false;
            _monitoringCts?.Dispose();
            _monitoringCts = null;

            _logger.LogInformation("Webhook monitoring stopped");
        }

        private async Task PollWebhooksAsync(CancellationToken ct)
        {
            var fromDate = DateTime.UtcNow.AddMinutes(-5);
            var toDate = DateTime.UtcNow;

            try
            {
                var railsResponse = await _httpClient.GetAsync(
                    $"{_railsWebhookEndpoint}/api/v1/webhooks/recent?from={fromDate:O}", ct);

                if (railsResponse.IsSuccessStatusCode)
                {
                    var content = await railsResponse.Content.ReadAsStringAsync(ct);
                    var events = System.Text.Json.JsonSerializer.Deserialize<List<WebhookEvent>>(content,
                        new System.Text.Json.JsonSerializerOptions { PropertyNameCaseInsensitive = true });

                    if (events != null)
                    {
                        foreach (var evt in events)
                        {
                            evt.WebhookSource = "rails.korenet.cloud";
                            _webhookEvents.TryAdd(evt.EventId, evt);
                        }
                    }
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error polling rails webhooks");
            }

            try
            {
                var connectResponse = await _httpClient.GetAsync(
                    $"{_connectWebhookEndpoint}/api/v1/webhooks/recent?from={fromDate:O}", ct);

                if (connectResponse.IsSuccessStatusCode)
                {
                    var content = await connectResponse.Content.ReadAsStringAsync(ct);
                    var events = System.Text.Json.JsonSerializer.Deserialize<List<WebhookEvent>>(content,
                        new System.Text.Json.JsonSerializerOptions { PropertyNameCaseInsensitive = true });

                    if (events != null)
                    {
                        foreach (var evt in events)
                        {
                            evt.WebhookSource = "connect.korenet.cloud";
                            _webhookEvents.TryAdd(evt.EventId, evt);
                        }
                    }
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error polling connect webhooks");
            }
        }

        private async Task<bool> ProcessWebhookPayloadAsync(WebhookEvent webhookEvent, CancellationToken ct)
        {
            try
            {
                if (string.IsNullOrEmpty(webhookEvent.Payload))
                {
                    _logger.LogWarning("Webhook event {EventId} has empty payload", webhookEvent.EventId);
                    return false;
                }

                var payload = System.Text.Json.JsonSerializer.Deserialize<Dictionary<string, object>>(webhookEvent.Payload,
                    new System.Text.Json.JsonSerializerOptions { PropertyNameCaseInsensitive = true });

                if (payload == null)
                {
                    _logger.LogWarning("Failed to parse webhook payload for event {EventId}", webhookEvent.EventId);
                    return false;
                }

                if (payload.TryGetValue("type", out var eventType))
                {
                    var type = eventType?.ToString() ?? string.Empty;

                    switch (type.ToLower())
                    {
                        case "payment.completed":
                        case "payment.received":
                            return await ProcessPaymentWebhookAsync(webhookEvent, payload, ct);

                        case "transfer.completed":
                        case "transfer.received":
                            return await ProcessTransferWebhookAsync(webhookEvent, payload, ct);

                        case "vault.updated":
                        case "vault.balance_changed":
                            return await ProcessVaultWebhookAsync(webhookEvent, payload, ct);

                        case "beneficiary.created":
                        case "beneficiary.updated":
                            return await ProcessBeneficiaryWebhookAsync(webhookEvent, payload, ct);

                        default:
                            _logger.LogInformation("Processing generic webhook type: {Type}", type);
                            return true;
                    }
                }

                return true;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error processing webhook payload for event {EventId}", webhookEvent.EventId);
                return false;
            }
        }

        private async Task<bool> ProcessPaymentWebhookAsync(
            WebhookEvent webhookEvent, 
            Dictionary<string, object> payload, 
            CancellationToken ct)
        {
            _logger.LogInformation("Processing payment webhook: {EventId}", webhookEvent.EventId);

            try
            {
                var json = System.Text.Json.JsonSerializer.Serialize(new
                {
                    WebhookEventId = webhookEvent.EventId,
                    Payload = payload,
                    ProcessedAt = DateTime.UtcNow
                });
                var content = new StringContent(json, System.Text.Encoding.UTF8, "application/json");

                var response = await _httpClient.PostAsync(
                    $"{_fabricDataEndpoint}/api/v1/payments/webhook", content, ct);

                return response.IsSuccessStatusCode;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error processing payment webhook");
                return false;
            }
        }

        private async Task<bool> ProcessTransferWebhookAsync(
            WebhookEvent webhookEvent, 
            Dictionary<string, object> payload, 
            CancellationToken ct)
        {
            _logger.LogInformation("Processing transfer webhook: {EventId}", webhookEvent.EventId);

            try
            {
                var json = System.Text.Json.JsonSerializer.Serialize(new
                {
                    WebhookEventId = webhookEvent.EventId,
                    Payload = payload,
                    ProcessedAt = DateTime.UtcNow
                });
                var content = new StringContent(json, System.Text.Encoding.UTF8, "application/json");

                var response = await _httpClient.PostAsync(
                    $"{_fabricDataEndpoint}/api/v1/transfers/webhook", content, ct);

                return response.IsSuccessStatusCode;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error processing transfer webhook");
                return false;
            }
        }

        private async Task<bool> ProcessVaultWebhookAsync(
            WebhookEvent webhookEvent, 
            Dictionary<string, object> payload, 
            CancellationToken ct)
        {
            _logger.LogInformation("Processing vault webhook: {EventId}", webhookEvent.EventId);

            try
            {
                var json = System.Text.Json.JsonSerializer.Serialize(new
                {
                    WebhookEventId = webhookEvent.EventId,
                    Payload = payload,
                    ProcessedAt = DateTime.UtcNow
                });
                var content = new StringContent(json, System.Text.Encoding.UTF8, "application/json");

                var response = await _httpClient.PostAsync(
                    $"{_fabricDataEndpoint}/api/v1/vaults/webhook", content, ct);

                return response.IsSuccessStatusCode;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error processing vault webhook");
                return false;
            }
        }

        private async Task<bool> ProcessBeneficiaryWebhookAsync(
            WebhookEvent webhookEvent, 
            Dictionary<string, object> payload, 
            CancellationToken ct)
        {
            _logger.LogInformation("Processing beneficiary webhook: {EventId}", webhookEvent.EventId);

            try
            {
                var json = System.Text.Json.JsonSerializer.Serialize(new
                {
                    WebhookEventId = webhookEvent.EventId,
                    Payload = payload,
                    ProcessedAt = DateTime.UtcNow
                });
                var content = new StringContent(json, System.Text.Encoding.UTF8, "application/json");

                var response = await _httpClient.PostAsync(
                    $"{_fabricDataEndpoint}/api/v1/beneficiaries/webhook", content, ct);

                return response.IsSuccessStatusCode;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error processing beneficiary webhook");
                return false;
            }
        }
    }
}
