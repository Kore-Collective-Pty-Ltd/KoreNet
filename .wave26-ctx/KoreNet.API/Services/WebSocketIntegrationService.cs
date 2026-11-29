using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Caching.Distributed;
using global::Common.Fabric.Messaging;
using global::Common.Fabric.Audit;
using Prometheus;
using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json;
using System.Threading.Tasks;

namespace KoreNet.API.Services
{
    public interface IWebSocketIntegrationService
    {
        Task<string> RegisterClientAsync(string clientId, List<string> eventTypes);
        Task UnregisterClientAsync(string clientId);
        Task BroadcastEventAsync(string eventType, object eventData);
        Task SendToClientAsync(string clientId, string eventType, object eventData);
        Task<List<string>> GetActiveClientsAsync();
        Task<ClientSubscription> GetClientSubscriptionAsync(string clientId);
    }

    public class WebSocketIntegrationService : IWebSocketIntegrationService
    {
        private static readonly Gauge ActiveConnections = Metrics
            .CreateGauge("korenet_websocket_connections_active",
                "Number of active WebSocket connections",
                new GaugeConfiguration { LabelNames = new[] { "connection_type" } });

        private static readonly Counter MessagesSent = Metrics
            .CreateCounter("korenet_websocket_messages_sent_total",
                "Total WebSocket messages sent",
                new CounterConfiguration { LabelNames = new[] { "event_type", "delivery_status" } });

        private static readonly Counter BroadcastsTotal = Metrics
            .CreateCounter("korenet_websocket_broadcasts_total",
                "Total WebSocket broadcasts",
                new CounterConfiguration { LabelNames = new[] { "event_type" } });

        private readonly ILogger<WebSocketIntegrationService> _logger;
        private readonly IMessageBus _messageBus;
        private readonly IAuditTrail _auditTrail;
        private readonly IDistributedCache _cache;

        private static readonly DistributedCacheEntryOptions ClientTtl =
            new() { AbsoluteExpirationRelativeToNow = TimeSpan.FromHours(2) };
        private static readonly DistributedCacheEntryOptions HistoryTtl =
            new() { AbsoluteExpirationRelativeToNow = TimeSpan.FromHours(1) };

        private static string ClientKey(string clientId) => $"ws:client:{clientId}";
        private static string HistoryKey(string eventType) => $"ws:history:{eventType}";
        private const string ActiveClientsKey = "ws:clients:active";

        private async Task AddToActiveClientsAsync(string clientId)
        {
            var raw = await _cache.GetStringAsync(ActiveClientsKey);
            var ids = raw != null ? System.Text.Json.JsonSerializer.Deserialize<HashSet<string>>(raw) ?? new() : new HashSet<string>();
            if (ids.Add(clientId))
                await _cache.SetStringAsync(ActiveClientsKey, System.Text.Json.JsonSerializer.Serialize(ids), ClientTtl);
        }

        private async Task RemoveFromActiveClientsAsync(string clientId)
        {
            var raw = await _cache.GetStringAsync(ActiveClientsKey);
            if (raw == null) return;
            var ids = System.Text.Json.JsonSerializer.Deserialize<HashSet<string>>(raw) ?? new();
            if (ids.Remove(clientId))
                await _cache.SetStringAsync(ActiveClientsKey, System.Text.Json.JsonSerializer.Serialize(ids), ClientTtl);
        }

        public WebSocketIntegrationService(
            ILogger<WebSocketIntegrationService> logger,
            IMessageBus messageBus,
            IAuditTrail auditTrail,
            IDistributedCache cache)
        {
            _logger = logger;
            _messageBus = messageBus;
            _auditTrail = auditTrail;
            _cache = cache;
        }

        private async Task<ClientSubscription?> GetClientAsync(string clientId)
        {
            var raw = await _cache.GetStringAsync(ClientKey(clientId));
            return raw != null ? JsonSerializer.Deserialize<ClientSubscription>(raw) : null;
        }

        private async Task SetClientAsync(ClientSubscription sub)
            => await _cache.SetStringAsync(ClientKey(sub.ClientId), JsonSerializer.Serialize(sub), ClientTtl);

        private async Task<List<WebSocketMessage>> GetHistoryAsync(string eventType)
        {
            var raw = await _cache.GetStringAsync(HistoryKey(eventType));
            return raw != null ? JsonSerializer.Deserialize<List<WebSocketMessage>>(raw) ?? new() : new();
        }

        private async Task SetHistoryAsync(string eventType, List<WebSocketMessage> history)
            => await _cache.SetStringAsync(HistoryKey(eventType), JsonSerializer.Serialize(history), HistoryTtl);

        public async Task<string> RegisterClientAsync(string clientId, List<string> eventTypes)
        {
            try
            {
                _logger.LogInformation("Registering WebSocket client {ClientId} for event types: {EventTypes}",
                    clientId, string.Join(", ", eventTypes));

                var subscription = new ClientSubscription
                {
                    ClientId = clientId,
                    EventTypes = eventTypes,
                    ConnectedAt = DateTime.UtcNow,
                    LastHeartbeat = DateTime.UtcNow,
                    IsActive = true
                };

                await SetClientAsync(subscription);
                await AddToActiveClientsAsync(clientId);
                ActiveConnections.WithLabels("websocket").Inc();

                await _auditTrail.LogAsync("WebSocket:ClientRegistered", new
                {
                    clientId,
                    eventTypes,
                    timestamp = DateTime.UtcNow
                });

                await _messageBus.PublishAsync("korenet.websocket.client_connected", new
                {
                    ClientId = clientId,
                    EventTypes = eventTypes,
                    Timestamp = DateTime.UtcNow
                });

                return clientId;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to register WebSocket client {ClientId}", clientId);
                throw;
            }
        }

        public async Task UnregisterClientAsync(string clientId)
        {
            try
            {
                _logger.LogInformation("Unregistering WebSocket client {ClientId}", clientId);

                var subscription = await GetClientAsync(clientId);
                if (subscription != null)
                {
                    subscription.IsActive = false;
                    subscription.DisconnectedAt = DateTime.UtcNow;
                    await SetClientAsync(subscription);
                    await RemoveFromActiveClientsAsync(clientId);
                    await _cache.RemoveAsync(ClientKey(clientId));

                    ActiveConnections.WithLabels("websocket").Dec();

                    await _auditTrail.LogAsync("WebSocket:ClientUnregistered", new
                    {
                        clientId,
                        connectedDuration = (subscription.DisconnectedAt - subscription.ConnectedAt)?.TotalMinutes,
                        timestamp = DateTime.UtcNow
                    });

                    await _messageBus.PublishAsync("korenet.websocket.client_disconnected", new
                    {
                        ClientId = clientId,
                        Timestamp = DateTime.UtcNow
                    });
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to unregister WebSocket client {ClientId}", clientId);
            }
        }

        public async Task BroadcastEventAsync(string eventType, object eventData)
        {
            try
            {
                _logger.LogInformation("Broadcasting WebSocket event: {EventType}", eventType);

                var message = new WebSocketMessage
                {
                    EventType = eventType,
                    Data = eventData,
                    Timestamp = DateTime.UtcNow,
                    MessageId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}"
                };

                // Publish to message bus for cluster-wide delivery; no per-pod client list enumeration
                await _messageBus.PublishAsync($"korenet.websocket.broadcast.{eventType}", new
                {
                    EventType = eventType,
                    Data = eventData,
                    Timestamp = DateTime.UtcNow
                });

                BroadcastsTotal.WithLabels(eventType).Inc();

                var history = await GetHistoryAsync(eventType);
                history.Add(message);
                if (history.Count > 100)
                    history = history.Skip(50).ToList();
                await SetHistoryAsync(eventType, history);

                await _auditTrail.LogAsync("WebSocket:EventBroadcasted", new
                {
                    eventType,
                    messageId = message.MessageId,
                    timestamp = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to broadcast WebSocket event {EventType}", eventType);
                MessagesSent.WithLabels(eventType, "failed").Inc();
            }
        }

        public async Task SendToClientAsync(string clientId, string eventType, object eventData)
        {
            try
            {
                var client = await GetClientAsync(clientId);
                if (client == null || !client.IsActive)
                {
                    _logger.LogWarning("Client {ClientId} not found or inactive", clientId);
                    MessagesSent.WithLabels(eventType, "client_not_found").Inc();
                    return;
                }

                client.LastHeartbeat = DateTime.UtcNow;
                await SetClientAsync(client);

                _logger.LogDebug("Sending WebSocket message to client {ClientId}: {EventType}", clientId, eventType);

                MessagesSent.WithLabels(eventType, "success").Inc();

                await _auditTrail.LogAsync("WebSocket:MessageSent", new
                {
                    clientId,
                    eventType,
                    timestamp = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to send WebSocket message to client {ClientId}", clientId);
                MessagesSent.WithLabels(eventType, "failed").Inc();
            }
        }

        public async Task<List<string>> GetActiveClientsAsync()
        {
            var raw = await _cache.GetStringAsync(ActiveClientsKey);
            if (raw == null) return new List<string>();
            var ids = System.Text.Json.JsonSerializer.Deserialize<HashSet<string>>(raw) ?? new();

            // Prune disconnected clients from the set
            var verified = new HashSet<string>();
            foreach (var id in ids)
            {
                var sub = await GetClientAsync(id);
                if (sub != null && sub.IsActive) verified.Add(id);
            }
            if (verified.Count != ids.Count)
                await _cache.SetStringAsync(ActiveClientsKey, System.Text.Json.JsonSerializer.Serialize(verified), ClientTtl);

            return verified.OrderBy(s => s).ToList();
        }

        public async Task<ClientSubscription> GetClientSubscriptionAsync(string clientId)
        {
            return await GetClientAsync(clientId);
        }
    }

    public class ClientSubscription
    {
        public string ClientId { get; set; }
        public List<string> EventTypes { get; set; }
        public DateTime ConnectedAt { get; set; }
        public DateTime? DisconnectedAt { get; set; }
        public DateTime LastHeartbeat { get; set; }
        public bool IsActive { get; set; }
    }

    public class WebSocketMessage
    {
        public string MessageId { get; set; }
        public string EventType { get; set; }
        public object Data { get; set; }
        public DateTime Timestamp { get; set; }
    }
}
