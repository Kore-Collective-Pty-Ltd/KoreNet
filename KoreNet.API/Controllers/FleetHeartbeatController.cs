using System;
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
    [AllowAnonymous]
    public class FleetHeartbeatController : ControllerBase
    {
        private readonly IFleetRegistry _fleetRegistry;
        private readonly IFleetHeartbeatStore _heartbeatStore;

        public FleetHeartbeatController(IFleetRegistry fleetRegistry, IFleetHeartbeatStore heartbeatStore)
        {
            _fleetRegistry = fleetRegistry;
            _heartbeatStore = heartbeatStore;
        }
        [HttpPost("{agentId}/heartbeat")]
        public IActionResult RecordHeartbeat(string agentId, CancellationToken ct = default)
        {
            var agent = _fleetRegistry.Agents.FirstOrDefault(a => a.AgentId == agentId);
            var source = Request.Headers["X-Heartbeat-Source"].FirstOrDefault() ?? "external";
            var errorCount = 0;
            if (int.TryParse(Request.Headers["X-Agent-Error-Count"].FirstOrDefault(), out var parsedErrors))
                errorCount = parsedErrors;

            _heartbeatStore.Record(agentId, source, errorCount, load: 0.05f);

            if (agent is null)
            {
                return Ok(new
                {
                    agentId,
                    shortName = agentId,
                    lastHeartbeat = DateTime.UtcNow,
                    source,
                    unregistered = true
                });
            }

            return Ok(new
            {
                agentId,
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

            var entries = _fleetRegistry.Agents.Select(agent =>
            {
                var hasHb = _heartbeatStore.TryGet(agent.AgentId, out var hb);
                return new
                {
                    agentId         = agent.AgentId,
                    shortName       = agent.ShortName,
                    displayName     = agent.DisplayName,
                    lastHeartbeat   = hasHb ? hb!.LastHeartbeat : (DateTime?)null,
                    eventsProcessed = hasHb ? hb!.EventsProcessed : 0,
                    errorCount      = hasHb ? hb!.ErrorCount : 0,
                    currentLoad     = hasHb ? hb!.CurrentLoad : 0f,
                    source          = hasHb ? hb!.Source : null,
                };
            }).ToList();

            return Ok(new
            {
                correlationId,
                agents     = entries,
                totalCount = entries.Count,
                seenCount  = entries.Count(e => e.lastHeartbeat is not null),
                timestamp  = DateTime.UtcNow
            });
        }
    }
}
