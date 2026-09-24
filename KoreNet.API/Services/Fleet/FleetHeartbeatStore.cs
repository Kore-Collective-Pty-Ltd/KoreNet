using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Linq;

namespace KoreNet.API.Services.Fleet
{
    public sealed class AgentHeartbeatState
    {
        public DateTime LastHeartbeat { get; set; }
        public int EventsProcessed { get; set; }
        public int ErrorCount { get; set; }
        public float CurrentLoad { get; set; }
        public string Source { get; set; } = "unknown";
    }

    public interface IFleetHeartbeatStore
    {
        void Record(string agentId, string? source = null, int errorCount = 0, float load = 0f);
        bool TryGet(string agentId, out AgentHeartbeatState state);
        IReadOnlyDictionary<string, AgentHeartbeatState> Snapshot();
    }

    public sealed class FleetHeartbeatStore : IFleetHeartbeatStore
    {
        private readonly ConcurrentDictionary<string, AgentHeartbeatState> _heartbeats = new();

        public void Record(string agentId, string? source = null, int errorCount = 0, float load = 0f)
        {
            _heartbeats.AddOrUpdate(
                agentId,
                _ => new AgentHeartbeatState
                {
                    LastHeartbeat = DateTime.UtcNow,
                    EventsProcessed = 1,
                    ErrorCount = errorCount,
                    CurrentLoad = load,
                    Source = source ?? "unknown"
                },
                (_, prev) => new AgentHeartbeatState
                {
                    LastHeartbeat = DateTime.UtcNow,
                    EventsProcessed = prev.EventsProcessed + 1,
                    ErrorCount = prev.ErrorCount + errorCount,
                    CurrentLoad = load,
                    Source = source ?? prev.Source
                });
        }

        public bool TryGet(string agentId, out AgentHeartbeatState state) =>
            _heartbeats.TryGetValue(agentId, out state!);

        public IReadOnlyDictionary<string, AgentHeartbeatState> Snapshot() =>
            _heartbeats.ToDictionary(kv => kv.Key, kv => kv.Value);
    }
}
