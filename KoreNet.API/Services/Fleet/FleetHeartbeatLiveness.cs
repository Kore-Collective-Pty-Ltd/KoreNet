using System;
using System.Collections.Generic;

namespace KoreNet.API.Services.Fleet
{
    /// <summary>
    /// Classifies heartbeat provenance. Sources that emit heartbeats on an
    /// agent's behalf rather than the agent self-reporting (the dominant one
    /// is the msteams-notification roster sweep) are activity, never liveness.
    /// </summary>
    public static class FleetHeartbeatLiveness
    {
        private static readonly HashSet<string> SweptHeartbeatSources =
            new(StringComparer.OrdinalIgnoreCase)
            { "msteams-notification", "roster-sweep", "fleet-seed", "seed" };

        public const string None = "none";
        public const string RosterSwept = "roster-swept";
        public const string Unverified = "unverified";
        public const string AgentReported = "agent-reported";

        public static string Classify(string? source)
        {
            if (source is null) return None;
            if (source.StartsWith("roster-sweep:", StringComparison.OrdinalIgnoreCase)
                || SweptHeartbeatSources.Contains(source))
                return RosterSwept;
            if (source.StartsWith("unverified:", StringComparison.OrdinalIgnoreCase))
                return Unverified;
            return AgentReported;
        }

        public static bool IsAgentSelfReported(string? source) =>
            Classify(source) == AgentReported;
    }
}
