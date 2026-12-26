using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;
using System;
using System.Linq;
using System.Text.Json;
using System.Text.RegularExpressions;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.Security;
using KoreNet.API.Messaging;
using KoreNet.API.Services.Fleet;

namespace KoreNet.API.Controllers
{
    /// <summary>
    /// Machine-facing task router used by Logic App control-plane responders
    /// (e.g. la-settlement-stall: POST /tools/route-task on SETTLEMENT_DISPATCH_FAILURE
    /// or ACK_TIMEOUT). Authentication is the fleet webhook signature contract —
    /// callers hold GENESIS_WEBHOOK_SECRET; no Bearer/AgentApiKey is sent by the
    /// Logic App action shape.
    /// </summary>
    [ApiController]
    [Route("tools")]
    [Authorize(Policy = "WebhookSignedOrMachine")]
    public class ToolsController : ControllerBase
    {
        private static readonly Regex SafeTopic = new(
            "^[a-z0-9][a-z0-9._-]{0,126}$",
            RegexOptions.Compiled | RegexOptions.CultureInvariant);

        private readonly IEventPublisher _eventPublisher;
        private readonly IFleetRegistry _fleetRegistry;
        private readonly IFleetHeartbeatStore _heartbeatStore;
        private readonly IFabricFleetRouteStore _fabricRouteStore;
        private readonly ILogger<ToolsController> _logger;

        public ToolsController(
            IEventPublisher eventPublisher,
            IFleetRegistry fleetRegistry,
            IFleetHeartbeatStore heartbeatStore,
            IFabricFleetRouteStore fabricRouteStore,
            ILogger<ToolsController> logger)
        {
            _eventPublisher = eventPublisher;
            _fleetRegistry = fleetRegistry;
            _heartbeatStore = heartbeatStore;
            _fabricRouteStore = fabricRouteStore;
            _logger = logger;
        }

        /// <summary>
        /// Route a task to a fleet agent's Service Bus topic. The caller names the
        /// destination topic directly (targetAgentTopic); when the topic is owned by
        /// a registered fleet agent the route is attributed to that agent.
        /// </summary>
        [HttpPost("route-task")]
        [RequireWebhookSignature]
        public async Task<IActionResult> RouteTask([FromBody] JsonElement body, CancellationToken ct = default)
        {
            var correlationId = body.TryGetProperty("correlationId", out var cid)
                ? cid.GetString() : null;
            if (string.IsNullOrWhiteSpace(correlationId))
                return BadRequest(new { error = "correlationId is required" });

            var targetAgentTopic = body.TryGetProperty("targetAgentTopic", out var tt)
                ? tt.GetString() : null;
            if (string.IsNullOrWhiteSpace(targetAgentTopic))
                return BadRequest(new { correlationId, error = "targetAgentTopic is required" });

            if (!SafeTopic.IsMatch(targetAgentTopic))
            {
                _logger.LogWarning("{CorrelationId} route-task rejected unsafe topic {Topic}",
                    correlationId, targetAgentTopic);
                return BadRequest(new { correlationId, error = "targetAgentTopic is not a valid topic name" });
            }

            var agent = _fleetRegistry.Agents.FirstOrDefault(a =>
                a.DomainTopics.Contains(targetAgentTopic, StringComparer.OrdinalIgnoreCase)
                || a.ErrorTopics.Contains(targetAgentTopic, StringComparer.OrdinalIgnoreCase)
                || string.Equals(a.AgentId, targetAgentTopic, StringComparison.OrdinalIgnoreCase)
                || string.Equals(a.ShortName, targetAgentTopic, StringComparison.OrdinalIgnoreCase));

            var routeId = Guid.NewGuid().ToString();
            var envelope = new
            {
                routeId,
                correlationId,
                causationId = body.TryGetProperty("causationId", out var caus) ? caus.GetString() : correlationId,
                targetAgentTopic,
                targetAgentId = agent?.AgentId,
                taskType = body.TryGetProperty("taskType", out var tt2) ? tt2.GetString() : "control-plane.task",
                payload = body.TryGetProperty("payload", out var pay) ? pay : (object?)null,
                source = body.TryGetProperty("source", out var src) ? src.GetString() : "logic-apps",
                routedBy = "korenet-api",
                routedAt = DateTime.UtcNow
            };

            try
            {
                await _eventPublisher.PublishAsync(targetAgentTopic, envelope, ct);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "{CorrelationId} route-task publish FAILED topic={Topic}", correlationId, targetAgentTopic);
                await TryPublishError("FLEET_ROUTE_PUBLISH_FAILED",
                    $"Publish to '{targetAgentTopic}' failed: {ex.Message}", correlationId, ct);
                return StatusCode(502, new
                {
                    correlationId,
                    routeId,
                    error = "fleet_topic_publish_failed",
                    targetAgentTopic
                });
            }

            _fabricRouteStore.RecordRoute(
                routeId,
                correlationId,
                agent?.AgentId ?? targetAgentTopic,
                agent?.DisplayName ?? targetAgentTopic,
                targetAgentTopic,
                envelope.taskType);

            if (agent is not null)
                _heartbeatStore.Record(agent.AgentId, "route-task", errorCount: 0, load: 0.1f);

            _logger.LogInformation(
                "{CorrelationId} route-task topic={Topic} agent={Agent} routeId={RouteId}",
                correlationId, targetAgentTopic, agent?.ShortName ?? "(unregistered)", routeId);

            return Accepted(new
            {
                correlationId,
                routeId,
                targetAgentTopic,
                targetAgentId = agent?.AgentId,
                targetAgentName = agent?.DisplayName,
                status = "queued",
                fabricRef = $"ROUTE-{routeId}",
                routedAt = DateTime.UtcNow
            });
        }

        private async Task TryPublishError(string code, string message, string correlationId, CancellationToken ct)
        {
            try
            {
                await _eventPublisher.PublishAsync("korenet-infrastructure-errors", new
                {
                    code,
                    message,
                    correlationId,
                    source = "korenet-api.tools",
                    severity = "HIGH",
                    timestamp = DateTime.UtcNow
                }, ct);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "{CorrelationId} route-task error-sink publish failed — error unsignalled", correlationId);
            }
        }
    }
}
