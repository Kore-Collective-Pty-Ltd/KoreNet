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
            if (agent is null)
                return NotFound(new { error = $"Agent {agentId} not found in fleet registry" });

            var source = Request.Headers["X-Heartbeat-Source"].FirstOrDefault() ?? "external";
            var errorCount = 0;
            if (int.TryParse(Request.Headers["X-Agent-Error-Count"].FirstOrDefault(), out var parsedErrors))
                errorCount = parsedErrors;

            _heartbeatStore.Record(agentId, source, errorCount, load: 0.05f);

            return Ok(new
            {
                agentId,
                shortName = agent.ShortName,
                lastHeartbeat = DateTime.UtcNow,
                source
            });
        }
    }
}
