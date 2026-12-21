using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using KoreNet.API.Messaging;
using KoreNet.API.Services.Fleet;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/v1/fleet")]
    [Authorize(AuthenticationSchemes = "Bearer,AgentApiKey")]
    public class FleetController : ControllerBase
    {
        private readonly IEventPublisher _eventPublisher;
        private readonly IFleetRegistry _fleetRegistry;
        private readonly IFleetManifestHealthService _manifestHealth;
        private readonly IFleetHeartbeatStore _heartbeatStore;
        private readonly IFabricFleetRouteStore _fabricRouteStore;
        private readonly ILogger<FleetController> _logger;

        public FleetController(
            IEventPublisher eventPublisher,
            IFleetRegistry fleetRegistry,
            IFleetManifestHealthService manifestHealth,
            IFleetHeartbeatStore heartbeatStore,
            IFabricFleetRouteStore fabricRouteStore,
            ILogger<FleetController> logger)
        {
            _eventPublisher = eventPublisher;
            _fleetRegistry = fleetRegistry;
            _manifestHealth = manifestHealth;
            _heartbeatStore = heartbeatStore;
            _fabricRouteStore = fabricRouteStore;
            _logger = logger;
        }
        /// <summary>
        /// List all agents in the KoreNet fleet.
        /// </summary>
        [HttpGet("agents")]
        public IActionResult QueryFleet(
            [FromQuery] string? status = "active",
            [FromQuery] string? topic = null,
            CancellationToken ct = default)
        {
            var correlationId = Request.Headers["X-Correlation-Id"].FirstOrDefault() ?? Guid.NewGuid().ToString();
            _logger.LogInformation("{CorrelationId} queryFleet status={Status} topic={Topic}", correlationId, status, topic);

            var agents = _fleetRegistry.Agents.AsEnumerable();
            if (!string.Equals(status, "all", StringComparison.OrdinalIgnoreCase))
            {
                var activeStatus = string.Equals(status, "inactive", StringComparison.OrdinalIgnoreCase) ? "inactive" : "active";
                agents = agents.Where(a => a.Status == activeStatus);
            }

            if (!string.IsNullOrEmpty(topic))
                agents = agents.Where(a => a.ErrorTopics.Contains(topic) || a.DomainTopics.Contains(topic));

            var list = agents.Select(a => new
            {
                agentId   = a.AgentId,
                shortName = a.ShortName,
                displayName = a.DisplayName,
                status    = a.Status,
                errorTopics  = a.ErrorTopics,
                domainTopics = a.DomainTopics,
                lastHeartbeat = _heartbeatStore.TryGet(a.AgentId, out var hb) ? hb.LastHeartbeat : (DateTime?)null
            }).ToList();

            return Ok(new
            {
                correlationId,
                agents = list,
                totalCount  = _fleetRegistry.Agents.Count,
                activeCount = _fleetRegistry.Agents.Count(a => a.Status == "active"),
                timestamp   = DateTime.UtcNow
            });
        }
        /// <summary>
        /// Get live status of a specific fleet agent.
        /// </summary>
        [HttpGet("agents/{agentId}/status")]
        public IActionResult GetAgentStatus(string agentId, CancellationToken ct = default)
        {
            var correlationId = Request.Headers["X-Correlation-Id"].FirstOrDefault() ?? Guid.NewGuid().ToString();
            var agent = _fleetRegistry.Agents.FirstOrDefault(a => a.AgentId == agentId);
            if (agent is null) return NotFound(new { correlationId, error = $"Agent {agentId} not found in fleet registry" });

            var hasHb = _heartbeatStore.TryGet(agentId, out var hb);
            var heartbeat = hasHb ? hb! : new AgentHeartbeatState { LastHeartbeat = DateTime.UtcNow.AddSeconds(-30) };

            return Ok(new
            {
                correlationId,
                agentId   = agent.AgentId,
                shortName = agent.ShortName,
                displayName = agent.DisplayName,
                status    = agent.Status,
                lastHeartbeat   = heartbeat.LastHeartbeat,
                eventsProcessed = heartbeat.EventsProcessed,
                errorCount      = heartbeat.ErrorCount,
                currentLoad     = heartbeat.CurrentLoad,
                timestamp       = DateTime.UtcNow
            });
        }
        /// <summary>
        /// Route a message or task to a specific fleet agent.
        /// </summary>
        [HttpPost("route")]
        public async Task<IActionResult> RouteToAgent([FromBody] JsonElement body, CancellationToken ct = default)
        {
            var correlationId = body.TryGetProperty("correlationId", out var cid) ? cid.GetString() : Guid.NewGuid().ToString();
            var targetAgentId = body.TryGetProperty("targetAgentId", out var tid) ? tid.GetString() : null;

            if (string.IsNullOrEmpty(targetAgentId))
                return BadRequest(new { correlationId, error = "targetAgentId is required" });

            var agent = _fleetRegistry.Agents.FirstOrDefault(a => a.AgentId == targetAgentId);
            if (agent is null)
            {
                await PublishError("ROUTING_AGENT_NOT_FOUND", $"Agent {targetAgentId} not found", correlationId!, "korenet-infrastructure-errors", ct);
                return NotFound(new { correlationId, error = $"Agent {targetAgentId} not found in fleet registry" });
            }

            var routeId = Guid.NewGuid().ToString();
            var message = body.TryGetProperty("message", out var msg) ? msg.GetString() : "";
            var priority = body.TryGetProperty("priority", out var pri) ? pri.GetString() : "normal";

            var envelope = new
            {
                routeId,
                correlationId,
                causationId    = body.TryGetProperty("causationId", out var caus) ? caus.GetString() : correlationId,
                targetAgentId,
                senderAgentId  = body.TryGetProperty("senderAgentId", out var sid) ? sid.GetString() : null,
                message,
                priority,
                payload        = body.TryGetProperty("payload", out var pay) ? pay : (object?)null,
                expectResponse = body.TryGetProperty("expectResponse", out var er) && er.GetBoolean(),
                queuedAt       = DateTime.UtcNow
            };

            var topic = agent.DomainTopics.FirstOrDefault() ?? "korenet-infrastructure-events";
            await _eventPublisher.PublishAsync(topic, envelope, ct);

            _fabricRouteStore.RecordRoute(
                routeId,
                correlationId!,
                targetAgentId,
                agent.DisplayName,
                topic,
                message);

            _heartbeatStore.Record(targetAgentId, "fleet-route", errorCount: 0, load: 0.1f);

            _logger.LogInformation("{CorrelationId} routeToAgent target={Target} topic={Topic} routeId={RouteId} fabricRef=ROUTE-{RouteId}",
                correlationId, agent.ShortName, topic, routeId, routeId);

            return Accepted(new
            {
                correlationId,
                routeId,
                targetAgentId,
                targetAgentName = agent.DisplayName,
                status  = "queued",
                topic,
                fabricRef = $"ROUTE-{routeId}",
                queuedAt = DateTime.UtcNow
            });
        }
        /// <summary>
        /// Validate all KoreNet agent manifest packages.
        /// </summary>
        [HttpGet("manifests/health")]
        public async Task<IActionResult> GetManifestHealth(CancellationToken ct = default)
        {
            var correlationId = Request.Headers["X-Correlation-Id"].FirstOrDefault() ?? Guid.NewGuid().ToString();
            var evaluated = await _manifestHealth.EvaluateAsync(ct);
            var byShortName = evaluated.ToDictionary(e => e.ShortName, StringComparer.OrdinalIgnoreCase);

            var agentHealth = _fleetRegistry.Agents.Select(a =>
            {
                var manifest = byShortName.TryGetValue(a.ShortName, out var m) ? m : null;
                var healthy = manifest != null && manifest.OverallHealth == "healthy";
                return new
                {
                    agentId = a.AgentId,
                    shortName = a.ShortName,
                    displayName = a.DisplayName,
                    status = healthy ? a.Status : "inactive",
                    manifestPresent = manifest?.ManifestPresent ?? false,
                    declarativeAgentPresent = manifest?.DeclarativeAgentPresent ?? false,
                    pluginPresent = manifest?.PluginPresent ?? false,
                    openApiPresent = manifest?.OpenApiPresent ?? false,
                    schemaValid = manifest?.SchemaValid ?? false,
                    githubDeclared = manifest?.GitHubDeclared ?? false,
                    eventHubDeclared = manifest?.EventHubDeclared ?? false,
                    graphApiDeclared = manifest?.GraphApiDeclared ?? false,
                    entraDeclared = manifest?.EntraDeclared ?? false,
                    integrationDomainsDeclared = manifest?.IntegrationDomainsDeclared ?? false,
                    overallHealth = healthy ? "healthy" : "unhealthy"
                };
            }).ToList();

            var healthyCount = agentHealth.Count(x => x.overallHealth == "healthy");
            var unhealthyCount = agentHealth.Count - healthyCount;

            return Ok(new
            {
                correlationId,
                timestamp = DateTime.UtcNow,
                totalAgents = agentHealth.Count,
                healthyAgents = healthyCount,
                unhealthyAgents = unhealthyCount,
                allHealthy = unhealthyCount == 0,
                agents = agentHealth,
                summary = unhealthyCount == 0
                    ? "All fleet manifest packages validated"
                    : $"{unhealthyCount} agent manifest package(s) failed validation"
            });
        }

        private async Task PublishError(string code, string message, string correlationId, string topic, CancellationToken ct)
        {
            try
            {
                await _eventPublisher.PublishAsync(topic, new
                {
                    correlationId,
                    severity  = "HIGH",
                    source    = "fleet-controller",
                    timestamp = DateTime.UtcNow,
                    error     = new { code, message, category = "fleet" }
                }, ct);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "{CorrelationId} Failed to publish error event to {Topic}", correlationId, topic);
            }
        }

    }
}
