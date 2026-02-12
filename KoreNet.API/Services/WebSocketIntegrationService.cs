using Microsoft.Extensions.Logging;
using global::Common.Fabric.Messaging;
using global::Common.Fabric.Audit;
using Prometheus;
using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Linq;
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

        private readonly ConcurrentDictionary<string, ClientSubscription> _clients = new();
        private readonly ConcurrentDictionary<string, List<WebSocketMessage>> _messageHistory = new();

        public WebSocketIntegrationService(
            ILogger<WebSocketIntegrationService> logger,
            IMessageBus messageBus,
            IAuditTrail auditTrail)
        {
            _logger = logger;
            _messageBus = messageBus;
            _auditTrail = auditTrail;
        }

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

                _clients.AddOrUpdate(clientId, subscription, (key, old) => subscription);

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

                if (_clients.TryRemove(clientId, out var subscription))
                {
                    subscription.IsActive = false;
                    subscription.DisconnectedAt = DateTime.UtcNow;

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

                var subscribedClients = _clients.Values
                    .Where(c => c.IsActive && c.EventTypes.Contains(eventType))
                    .ToList();

                var deliveryTasks = subscribedClients.Select(client =>
                    SendToClientAsync(client.ClientId, eventType, eventData)
                );

                await Task.WhenAll(deliveryTasks);

                BroadcastsTotal.WithLabels(eventType).Inc();

                if (!_messageHistory.ContainsKey(eventType))
                {
                    _messageHistory[eventType] = new List<WebSocketMessage>();
                }

                _messageHistory[eventType].Add(message);

                if (_messageHistory[eventType].Count > 100)
                {
                    _messageHistory[eventType] = _messageHistory[eventType].Skip(50).ToList();
                }

                await _auditTrail.LogAsync("WebSocket:EventBroadcasted", new
                {
                    eventType,
                    recipientCount = subscribedClients.Count,
                    messageId = message.MessageId,
                    timestamp = DateTime.UtcNow
                });

                await _messageBus.PublishAsync($"korenet.websocket.broadcast.{eventType}", new
                {
                    EventType = eventType,
                    Data = eventData,
                    RecipientCount = subscribedClients.Count,
                    Timestamp = DateTime.UtcNow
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
                if (!_clients.TryGetValue(clientId, out var client) || !client.IsActive)
                {
                    _logger.LogWarning("Client {ClientId} not found or inactive", clientId);
                    MessagesSent.WithLabels(eventType, "client_not_found").Inc();
                    return;
                }

                client.LastHeartbeat = DateTime.UtcNow;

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
            var activeClients = _clients.Values
                .Where(c => c.IsActive && (DateTime.UtcNow - c.LastHeartbeat).TotalMinutes < 5)
                .Select(c => c.ClientId)
                .ToList();

            return await Task.FromResult(activeClients);
        }

        public async Task<ClientSubscription> GetClientSubscriptionAsync(string clientId)
        {
            _clients.TryGetValue(clientId, out var subscription);
            return await Task.FromResult(subscription);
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
