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

    public static class FleetHeartbeatLiveness
    {
        private static readonly HashSet<string> SweptHeartbeatSources =
            new(StringComparer.OrdinalIgnoreCase)
            { "msteams-notification", "roster-sweep", "fleet-seed", "seed" };

        public static string Classify(string? source)
        {
            if (source is null) return "none";
            if (source.StartsWith("roster-sweep:", StringComparison.OrdinalIgnoreCase)
                || SweptHeartbeatSources.Contains(source))
                return "roster-swept";   // emitted on the agent's behalf — NOT liveness
            if (source.StartsWith("unverified:", StringComparison.OrdinalIgnoreCase))
                return "unverified";     // anonymous claim — unprovenanced activity
            return "agent-reported";     // the agent reported itself
        }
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
