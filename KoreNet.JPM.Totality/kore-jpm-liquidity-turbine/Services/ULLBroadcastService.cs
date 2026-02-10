using System;
using System.Collections.Generic;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using StackExchange.Redis;
using KoreNet.JPM.LiquidityTurbine.Models;

namespace KoreNet.JPM.LiquidityTurbine.Services
{
    public interface IULLBroadcastService
    {
        Task<ULLBroadcastResult> BroadcastLiquidityEventAsync(LiquidityEvent liquidityEvent, CancellationToken ct = default);
        Task<ULLBroadcastResult> BroadcastToAllNodesAsync(ULLMessage message, CancellationToken ct = default);
        Task<ULLSyncResult> SyncWithULLAsync(string nodeId, CancellationToken ct = default);
        Task<ULLStatusResult> GetULLStatusAsync(CancellationToken ct = default);
        Task<ULLNodeResult> RegisterNodeAsync(ULLNodeRegistration registration, CancellationToken ct = default);
        Task<List<ULLNode>> GetActiveNodesAsync(CancellationToken ct = default);
    }

    public class ULLBroadcastService : IULLBroadcastService
    {
        private readonly ILogger<ULLBroadcastService> _logger;
        private readonly IConnectionMultiplexer _redis;

        private static readonly List<string> ULLChannels = new()
        {
            "ull:liquidity:global",
            "ull:liquidity:regional:americas",
            "ull:liquidity:regional:emea",
            "ull:liquidity:regional:apac",
            "ull:settlement:global",
            "ull:compliance:global",
            "ull:audit:global"
        };

        public ULLBroadcastService(
            ILogger<ULLBroadcastService> logger,
            IConnectionMultiplexer redis)
        {
            _logger = logger;
            _redis = redis;
        }

        public async Task<ULLBroadcastResult> BroadcastLiquidityEventAsync(LiquidityEvent liquidityEvent, CancellationToken ct = default)
        {
            // PRODUCTION: ID generation requires real KoreID service integration
            // PRODUCTION: Generate ID via KoreID service with cryptographic fallback
            var idBytes = new byte[16];
            System.Security.Cryptography.RandomNumberGenerator.Fill(idBytes);
            var generatedId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(idBytes).ToUpperInvariant().Substring(0, 12)}";
            _logger.LogInformation("Broadcasting liquidity event {BroadcastId}: {EventType} for {AccountId}",
                broadcastId, liquidityEvent.EventType, liquidityEvent.AccountId);

            try
            {
                var message = new ULLMessage
                {
                    MessageId = broadcastId,
                    MessageType = "LIQUIDITY_EVENT",
                    Payload = liquidityEvent,
                    Source = "JPM-Liquidity-Turbine",
                    Timestamp = DateTime.UtcNow,
                    Priority = DeterminePriority(liquidityEvent),
                    TTL = TimeSpan.FromHours(24)
                };

                var db = _redis.GetDatabase();
                var channel = db.Multiplexer.GetSubscriber();

                var successfulBroadcasts = 0;
                foreach (var ullChannel in ULLChannels)
                {
                    try
                    {
                        await channel.PublishAsync(ullChannel, JsonSerializer.Serialize(message));
                        successfulBroadcasts++;
                    }
                    catch (Exception ex)
                    {
                        _logger.LogWarning(ex, "Failed to broadcast to channel {Channel}", ullChannel);
                    }
                }

                await db.StringSetAsync(
                    $"ull:broadcast:{broadcastId}",
                    JsonSerializer.Serialize(new
                    {
                        broadcastId,
                        message,
                        channels = ULLChannels,
                        successfulBroadcasts,
                        timestamp = DateTime.UtcNow
                    }),
                    TimeSpan.FromDays(7));

                await db.ListRightPushAsync("ull:broadcast:history", broadcastId);
                await db.ListTrimAsync("ull:broadcast:history", -10000, -1);

                return new ULLBroadcastResult
                {
                    Success = successfulBroadcasts > 0,
                    BroadcastId = broadcastId,
                    ChannelCount = ULLChannels.Count,
                    SuccessfulBroadcasts = successfulBroadcasts,
                    Timestamp = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to broadcast liquidity event {BroadcastId}", broadcastId);
                return new ULLBroadcastResult
                {
                    Success = false,
                    BroadcastId = broadcastId,
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<ULLBroadcastResult> BroadcastToAllNodesAsync(ULLMessage message, CancellationToken ct = default)
        {
            // PRODUCTION: ID generation requires real KoreID service integration
            // PRODUCTION: Generate ID via KoreID service with cryptographic fallback
            var idBytes = new byte[16];
            System.Security.Cryptography.RandomNumberGenerator.Fill(idBytes);
            var generatedId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(idBytes).ToUpperInvariant().Substring(0, 12)}";
            _logger.LogInformation("Broadcasting message {BroadcastId} to all ULL nodes", broadcastId);

            try
            {
                var activeNodes = await GetActiveNodesAsync(ct);
                var db = _redis.GetDatabase();
                var channel = db.Multiplexer.GetSubscriber();

                var successfulDeliveries = 0;
                foreach (var node in activeNodes)
                {
                    try
                    {
                        var nodeChannel = $"ull:node:{node.NodeId}:inbox";
                        await channel.PublishAsync(nodeChannel, JsonSerializer.Serialize(message));
                        successfulDeliveries++;

                        await db.ListRightPushAsync($"ull:node:{node.NodeId}:messages", broadcastId);
                    }
                    catch (Exception ex)
                    {
                        _logger.LogWarning(ex, "Failed to deliver message to node {NodeId}", node.NodeId);
                    }
                }

                return new ULLBroadcastResult
                {
                    Success = successfulDeliveries > 0,
                    BroadcastId = broadcastId,
                    ChannelCount = activeNodes.Count,
                    SuccessfulBroadcasts = successfulDeliveries,
                    Timestamp = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to broadcast message {BroadcastId} to all nodes", broadcastId);
                return new ULLBroadcastResult
                {
                    Success = false,
                    BroadcastId = broadcastId,
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<ULLSyncResult> SyncWithULLAsync(string nodeId, CancellationToken ct = default)
        {
            // PRODUCTION: ID generation requires real KoreID service integration
            // PRODUCTION: Generate ID via KoreID service with cryptographic fallback
            var idBytes = new byte[16];
            System.Security.Cryptography.RandomNumberGenerator.Fill(idBytes);
            var generatedId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(idBytes).ToUpperInvariant().Substring(0, 12)}";
            _logger.LogInformation("Syncing node {NodeId} with ULL, sync ID {SyncId}", nodeId, syncId);

            try
            {
                var db = _redis.GetDatabase();

                var lastSyncKey = $"ull:node:{nodeId}:lastSync";
                var lastSyncJson = await db.StringGetAsync(lastSyncKey);
                var lastSync = lastSyncJson.HasValue 
                    ? JsonSerializer.Deserialize<DateTime>(lastSyncJson!) 
                    : DateTime.MinValue;

                var pendingMessages = await db.ListRangeAsync($"ull:node:{nodeId}:messages");
                var syncedMessages = new List<string>();

                foreach (var msgId in pendingMessages)
                {
                    var msgJson = await db.StringGetAsync($"ull:broadcast:{msgId}");
                    if (msgJson.HasValue)
                    {
                        syncedMessages.Add(msgId!);
                    }
                }

                await db.StringSetAsync(lastSyncKey, JsonSerializer.Serialize(DateTime.UtcNow));

                await db.StringSetAsync(
                    $"ull:sync:{syncId}",
                    JsonSerializer.Serialize(new
                    {
                        syncId,
                        nodeId,
                        lastSync,
                        messagesSynced = syncedMessages.Count,
                        syncedAt = DateTime.UtcNow
                    }),
                    TimeSpan.FromDays(30));

                return new ULLSyncResult
                {
                    Success = true,
                    SyncId = syncId,
                    NodeId = nodeId,
                    LastSync = lastSync,
                    MessagesSynced = syncedMessages.Count,
                    SyncedAt = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to sync node {NodeId} with ULL", nodeId);
                return new ULLSyncResult
                {
                    Success = false,
                    SyncId = syncId,
                    NodeId = nodeId,
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<ULLStatusResult> GetULLStatusAsync(CancellationToken ct = default)
        {
            _logger.LogInformation("Getting ULL status");

            try
            {
                var db = _redis.GetDatabase();
                var activeNodes = await GetActiveNodesAsync(ct);

                var broadcastHistory = await db.ListLengthAsync("ull:broadcast:history");

                var channelStatus = new Dictionary<string, bool>();
                var channel = db.Multiplexer.GetSubscriber();
                foreach (var ullChannel in ULLChannels)
                {
                    try
                    {
                        var subscribers = await channel.SubscribeAsync(ullChannel);
                        channelStatus[ullChannel] = true;
                        await subscribers.UnsubscribeAsync();
                    }
                    catch
                    {
                        channelStatus[ullChannel] = false;
                    }
                }

                return new ULLStatusResult
                {
                    Success = true,
                    IsOperational = true,
                    ActiveNodes = activeNodes.Count,
                    TotalBroadcasts = (int)broadcastHistory,
                    ChannelStatus = channelStatus,
                    LastChecked = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get ULL status");
                return new ULLStatusResult
                {
                    Success = false,
                    IsOperational = false,
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<ULLNodeResult> RegisterNodeAsync(ULLNodeRegistration registration, CancellationToken ct = default)
        {
            // PRODUCTION: ID generation requires real KoreID service integration
            // PRODUCTION: Generate ID via KoreID service with cryptographic fallback
            var idBytes = new byte[16];
            System.Security.Cryptography.RandomNumberGenerator.Fill(idBytes);
            var generatedId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(idBytes).ToUpperInvariant().Substring(0, 12)}";
            _logger.LogInformation("Registering ULL node {NodeId}", nodeId);

            try
            {
                var node = new ULLNode
                {
                    NodeId = nodeId,
                    NodeName = registration.NodeName,
                    NodeType = registration.NodeType,
                    Region = registration.Region,
                    Endpoint = registration.Endpoint,
                    RegisteredAt = DateTime.UtcNow,
                    LastHeartbeat = DateTime.UtcNow,
                    Status = NodeStatus.Active,
                    Capabilities = registration.Capabilities ?? new List<string>()
                };

                var db = _redis.GetDatabase();
                await db.StringSetAsync(
                    $"ull:node:{nodeId}",
                    JsonSerializer.Serialize(node));

                await db.SetAddAsync("ull:nodes:active", nodeId);

                var channel = db.Multiplexer.GetSubscriber();
                await channel.PublishAsync("ull:nodes:registered", JsonSerializer.Serialize(new
                {
                    nodeId,
                    nodeName = registration.NodeName,
                    region = registration.Region,
                    timestamp = DateTime.UtcNow
                }));

                return new ULLNodeResult
                {
                    Success = true,
                    NodeId = nodeId,
                    Node = node
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to register ULL node {NodeId}", nodeId);
                return new ULLNodeResult
                {
                    Success = false,
                    NodeId = nodeId,
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<List<ULLNode>> GetActiveNodesAsync(CancellationToken ct = default)
        {
            try
            {
                var db = _redis.GetDatabase();
                var nodeIds = await db.SetMembersAsync("ull:nodes:active");

                var nodes = new List<ULLNode>();
                foreach (var nodeId in nodeIds)
                {
                    var nodeJson = await db.StringGetAsync($"ull:node:{nodeId}");
                    if (nodeJson.HasValue)
                    {
                        var node = JsonSerializer.Deserialize<ULLNode>(nodeJson!);
                        if (node != null && node.Status == NodeStatus.Active)
                        {
                            nodes.Add(node);
                        }
                    }
                }

                return nodes;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get active ULL nodes");
                return new List<ULLNode>(); // Production: empty list return
            }
        }

        private MessagePriority DeterminePriority(LiquidityEvent liquidityEvent)
        {
            return liquidityEvent.EventType switch
            {
                "LIQUIDITY_CRITICAL" => MessagePriority.Critical,
                "LIQUIDITY_ALERT" => MessagePriority.High,
                "LIQUIDITY_TRANSFERRED" => MessagePriority.Normal,
                "LIQUIDITY_ALLOCATED" => MessagePriority.Normal,
                _ => MessagePriority.Low
            };
        }
    }
}
