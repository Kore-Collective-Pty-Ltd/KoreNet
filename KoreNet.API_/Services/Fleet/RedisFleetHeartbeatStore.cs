using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json;
using Microsoft.Extensions.Logging;
using StackExchange.Redis;

namespace KoreNet.API.Services.Fleet
{
    /// <summary>
    /// Redis-backed heartbeat store so fleet liveness is visible across all API replicas.
    /// </summary>
    public sealed class RedisFleetHeartbeatStore : IFleetHeartbeatStore
    {
        private const string KeyPrefix = "korenet:fleet:heartbeat:";
        private static readonly TimeSpan Ttl = TimeSpan.FromMinutes(10);

        private readonly IConnectionMultiplexer _redis;
        private readonly ILogger<RedisFleetHeartbeatStore> _logger;

        public RedisFleetHeartbeatStore(IConnectionMultiplexer redis, ILogger<RedisFleetHeartbeatStore> logger)
        {
            _redis = redis;
            _logger = logger;
        }

        public void Record(string agentId, string? source = null, int errorCount = 0, float load = 0f)
        {
            if (string.IsNullOrWhiteSpace(agentId))
                return;

            try
            {
                var db = _redis.GetDatabase();
                var existing = TryDeserialize(db.StringGet(KeyPrefix + agentId));
                var state = new AgentHeartbeatState
                {
                    LastHeartbeat = DateTime.UtcNow,
                    EventsProcessed = (existing?.EventsProcessed ?? 0) + 1,
                    ErrorCount = (existing?.ErrorCount ?? 0) + errorCount,
                    CurrentLoad = load,
                    Source = source ?? existing?.Source ?? "unknown"
                };

                db.StringSet(KeyPrefix + agentId, JsonSerializer.Serialize(state), Ttl);
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Failed to record fleet heartbeat for {AgentId} in Redis", agentId);
            }
        }

        public bool TryGet(string agentId, out AgentHeartbeatState state)
        {
            state = null!;
            if (string.IsNullOrWhiteSpace(agentId))
                return false;

            try
            {
                var db = _redis.GetDatabase();
                var payload = db.StringGet(KeyPrefix + agentId);
                var parsed = TryDeserialize(payload);
                if (parsed is null)
                    return false;

                state = parsed;
                return true;
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Failed to read fleet heartbeat for {AgentId} from Redis", agentId);
                return false;
            }
        }

        public IReadOnlyDictionary<string, AgentHeartbeatState> Snapshot()
        {
            try
            {
                var db = _redis.GetDatabase();
                var server = _redis.GetServer(_redis.GetEndPoints().First());
                var keys = server.Keys(pattern: KeyPrefix + "*").ToArray();
                var snapshot = new Dictionary<string, AgentHeartbeatState>(StringComparer.OrdinalIgnoreCase);

                foreach (var key in keys)
                {
                    var agentId = key.ToString()[KeyPrefix.Length..];
                    var parsed = TryDeserialize(db.StringGet(key));
                    if (parsed is not null)
                        snapshot[agentId] = parsed;
                }

                return snapshot;
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Failed to snapshot fleet heartbeats from Redis");
                return new Dictionary<string, AgentHeartbeatState>();
            }
        }

        private static AgentHeartbeatState? TryDeserialize(RedisValue payload)
        {
            if (payload.IsNullOrEmpty)
                return null;

            try
            {
                return JsonSerializer.Deserialize<AgentHeartbeatState>((string)payload!);
            }
            catch
            {
                return null;
            }
        }
    }
}
