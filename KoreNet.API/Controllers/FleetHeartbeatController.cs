using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using KoreNet.API.Services.Fleet;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/v1/fleet/agents")]
    [Authorize(Policy = "ServiceCaller")]
    public class FleetHeartbeatController : ControllerBase
    {
        private readonly IFleetRegistry _fleetRegistry;
        private readonly IFleetHeartbeatStore _heartbeatStore;

        /// <summary>
        /// Sources that emit heartbeats on an agent's behalf rather than the
        /// agent self-reporting. The dominant one is the msteams-notification
        /// roster sweep: one service iterates the static BotAgents roster and
        /// posts a heartbeat per entry — which proves the sweeper is alive, not
        /// the agent. Such records are activity, never liveness.
        /// </summary>
        private static readonly HashSet<string> SweptHeartbeatSources =
            new(StringComparer.OrdinalIgnoreCase)
            { "msteams-notification", "roster-sweep", "fleet-seed", "seed" };

        private static string LivenessClass(string? source) =>
            FleetHeartbeatLiveness.Classify(source);

        /// <summary>
        /// A heartbeat older than this is stale regardless of liveness class.
        /// Generous by design: it flags silence, it does not assert death.
        /// </summary>
        private static readonly TimeSpan StaleAfter = TimeSpan.FromMinutes(30);

        public FleetHeartbeatController(IFleetRegistry fleetRegistry, IFleetHeartbeatStore heartbeatStore)
        {
            _fleetRegistry = fleetRegistry;
            _heartbeatStore = heartbeatStore;
        }
        [HttpPost("{agentId}/heartbeat")]
        public IActionResult RecordHeartbeat(string agentId, CancellationToken ct = default)
        {
            var requestedAgentId = agentId;
            var agent = _fleetRegistry.Agents.FirstOrDefault(a =>
                string.Equals(a.AgentId, requestedAgentId, StringComparison.OrdinalIgnoreCase)
                || string.Equals(a.ShortName, requestedAgentId, StringComparison.OrdinalIgnoreCase)
                || string.Equals(a.DisplayName, requestedAgentId, StringComparison.OrdinalIgnoreCase));
            var canonicalAgentId = agent?.AgentId ?? requestedAgentId;
            var source = Request.Headers["X-Heartbeat-Source"].FirstOrDefault() ?? "external";
            // A caller declaring itself a proxy/sweep is honoured literally —
            // the record can never classify as liveness regardless of the
            // claimed source string.
            var synthetic = Request.Headers["X-Heartbeat-Synthetic"].FirstOrDefault();
            if (!string.IsNullOrWhiteSpace(synthetic))
                source = $"roster-sweep:{synthetic}:{source}";
            else if (User.Identity?.IsAuthenticated != true
                && !SweptHeartbeatSources.Contains(source))
                // Anonymous callers may not claim agent identity: whatever they
                // supply is unverified activity, not self-reported liveness.
                source = $"unverified:{source}";
            var errorCount = 0;
            if (int.TryParse(Request.Headers["X-Agent-Error-Count"].FirstOrDefault(), out var parsedErrors))
                errorCount = parsedErrors;

            _heartbeatStore.Record(canonicalAgentId, source, errorCount, load: 0.05f);

            if (agent is null)
            {
                return Ok(new
                {
                    agentId = canonicalAgentId,
                    requestedAgentId,
                    shortName = canonicalAgentId,
                    lastHeartbeat = DateTime.UtcNow,
                    source,
                    unregistered = true
                });
            }

            return Ok(new
            {
                agentId = canonicalAgentId,
                requestedAgentId,
                shortName = agent.ShortName,
                lastHeartbeat = DateTime.UtcNow,
                source
            });
        }

        /// <summary>
        /// (Slice F) Snapshot of the in-memory heartbeat store for every registered agent.
        /// Read-only.  Returns one entry per agent in the fleet registry; agents that
        /// have not yet reported a heartbeat are returned with <c>lastHeartbeat=null</c>
        /// so consumers can distinguish "never seen" from "stale".
        /// </summary>
        [HttpGet("heartbeats")]
        public IActionResult GetHeartbeats(CancellationToken ct = default)
        {
            var correlationId = Request.Headers["X-Correlation-Id"].FirstOrDefault() ?? Guid.NewGuid().ToString();

            var now = DateTime.UtcNow;
            var entries = _fleetRegistry.Agents.Select(agent =>
            {
                var hasHb = _heartbeatStore.TryGet(agent.AgentId, out var hb);
                var lastHeartbeat = hasHb ? hb!.LastHeartbeat : (DateTime?)null;
                var ageSeconds = lastHeartbeat is null ? (double?)null : (now - lastHeartbeat.Value).TotalSeconds;
                return new
                {
                    agentId         = agent.AgentId,
                    shortName       = agent.ShortName,
                    displayName     = agent.DisplayName,
                    lastHeartbeat   = lastHeartbeat,
                    ageSeconds      = ageSeconds,
                    isStale         = ageSeconds is not null && ageSeconds > StaleAfter.TotalSeconds,
                    eventsProcessed = hasHb ? hb!.EventsProcessed : 0,
                    errorCount      = hasHb ? hb!.ErrorCount : 0,
                    currentLoad     = hasHb ? hb!.CurrentLoad : 0f,
                    source          = hasHb ? hb!.Source : null,
                    livenessClass   = LivenessClass(hasHb ? hb!.Source : null),
                };
            }).ToList();

            return Ok(new
            {
                correlationId,
                agents     = entries,
                totalCount = entries.Count,
                seenCount  = entries.Count(e => e.lastHeartbeat is not null),
                staleCount = entries.Count(e => e.isStale),
                agentReportedCount = entries.Count(e => e.livenessClass == "agent-reported"),
                rosterSweptCount   = entries.Count(e => e.livenessClass == "roster-swept"),
                staleThresholdSeconds = StaleAfter.TotalSeconds,
                timestamp  = now
            });
        }
    }
}
