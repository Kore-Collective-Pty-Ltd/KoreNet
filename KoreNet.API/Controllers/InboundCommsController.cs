using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using KoreNet.API.Messaging;
using KoreNet.API.Services.Fleet;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Controllers
{
    /// <summary>
    /// Inbound two-way receiver bridging Microsoft Teams / Microsoft Graph and the
    /// KoreNet sovereign agent fleet into the platform event bus.
    ///
    /// This is the inbound complement to the existing outbound surfaces
    /// (<see cref="GraphController"/> sends Teams messages/cards; the GBCC bridge
    /// pushes control-plane events to <c>korenet-teams-events</c>). Here, external
    /// callbacks land and are republished onto the buses the fleet already consumes:
    ///   - Microsoft Graph change notifications  -> <c>korenet-graph-events</c>
    ///   - Teams outgoing-webhook / Action.Submit -> <c>korenet-teams-events</c> + fleet dispatch
    ///   - Direct fleet command callbacks         -> <c>korenet-fleet-commands</c> + agent domain topic
    ///
    /// All callback surfaces are fail-closed: when a validation secret is configured,
    /// a missing/invalid signature is rejected (401) and never fabricates success.
    /// </summary>
    [ApiController]
    [Route("api/v1")]
    public sealed class InboundCommsController : ControllerBase
    {
        private const string GraphEventsTopic = "korenet-graph-events";
        private const string TeamsEventsTopic = "korenet-teams-events";
        private const string FleetCommandsTopic = "korenet-fleet-commands";
        private const string InfraErrorsTopic = "korenet-infrastructure-errors";

        private readonly IEventPublisher _eventPublisher;
        private readonly IFleetRegistry _fleetRegistry;
        private readonly IConfiguration _config;
        private readonly ILogger<InboundCommsController> _logger;

        public InboundCommsController(
            IEventPublisher eventPublisher,
            IFleetRegistry fleetRegistry,
            IConfiguration config,
            ILogger<InboundCommsController> logger)
        {
            _eventPublisher = eventPublisher;
            _fleetRegistry = fleetRegistry;
            _config = config;
            _logger = logger;
        }

        /// <summary>
        /// Microsoft Graph change-notification webhook (Teams channels, chats, ops mailbox).
        /// Handles the subscription validation handshake and republishes notifications to
        /// <c>korenet-graph-events</c> after validating <c>clientState</c> (fail-closed).
        /// </summary>
        [HttpPost("graph/notifications")]
        [AllowAnonymous]
        public async Task<IActionResult> GraphNotifications(
            [FromQuery(Name = "validationToken")] string? validationToken,
            CancellationToken ct = default)
        {
            // Graph subscription validation handshake: echo the token as text/plain within 10s.
            if (!string.IsNullOrEmpty(validationToken))
            {
                _logger.LogInformation("Graph subscription validation handshake received");
                return Content(validationToken, "text/plain");
            }

            var correlationId = ResolveCorrelationId();
            string raw;
            using (var reader = new StreamReader(Request.Body, Encoding.UTF8))
                raw = await reader.ReadToEndAsync(ct);

            if (string.IsNullOrWhiteSpace(raw))
                return BadRequest(new { correlationId, error = "Empty Graph notification body" });

            try
            {
                using var doc = JsonDocument.Parse(raw);
                if (!doc.RootElement.TryGetProperty("value", out var notifications)
                    || notifications.ValueKind != JsonValueKind.Array)
                    return BadRequest(new { correlationId, error = "Graph notification missing 'value' array" });

                var expectedClientState = GetFirstReal(
                    _config["MicrosoftGraph:WebhookClientState"],
                    Environment.GetEnvironmentVariable("GRAPH_WEBHOOK_CLIENT_STATE"));

                var accepted = 0;
                var rejected = 0;
                foreach (var n in notifications.EnumerateArray())
                {
                    var clientState = n.TryGetProperty("clientState", out var cs) ? cs.GetString() : null;

                    // Fail-closed: when a clientState secret is configured, every notification
                    // must present it. A mismatch is dropped, never republished.
                    if (!string.IsNullOrEmpty(expectedClientState)
                        && !FixedTimeEquals(clientState, expectedClientState))
                    {
                        rejected++;
                        _logger.LogWarning(
                            "{CorrelationId} Graph notification rejected: clientState mismatch (fail-closed)",
                            correlationId);
                        continue;
                    }

                    await _eventPublisher.PublishAsync(GraphEventsTopic, new
                    {
                        correlationId,
                        source = "msgraph.webhook",
                        changeType = n.TryGetProperty("changeType", out var ctp) ? ctp.GetString() : null,
                        resource = n.TryGetProperty("resource", out var res) ? res.GetString() : null,
                        subscriptionId = n.TryGetProperty("subscriptionId", out var sid) ? sid.GetString() : null,
                        tenantId = n.TryGetProperty("tenantId", out var tid) ? tid.GetString() : null,
                        resourceData = n.TryGetProperty("resourceData", out var rd) ? rd.GetRawText() : null,
                        receivedAt = DateTime.UtcNow
                    }, ct);
                    accepted++;
                }

                _logger.LogInformation(
                    "{CorrelationId} Graph notifications processed accepted={Accepted} rejected={Rejected}",
                    correlationId, accepted, rejected);

                // 202: Graph only requires a fast 2xx; downstream consumers do the work.
                return Accepted(new { correlationId, accepted, rejected, topic = GraphEventsTopic });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "{CorrelationId} Graph notification processing failed", correlationId);
                await PublishErrorAsync("UNHANDLED_EXCEPTION", ex.Message, correlationId, ct);
                return StatusCode(500, new { correlationId, error = "Graph notification error. Error event published." });
            }
        }

        /// <summary>
        /// Teams inbound surface (Outgoing Webhook / Action.Submit). Validates the Teams
        /// HMAC signature (fail-closed when configured), republishes to <c>korenet-teams-events</c>,
        /// resolves the addressed fleet agent and dispatches a command, then returns a
        /// Teams-compatible message for the two-way reply.
        /// </summary>
        [HttpPost("teams/inbound")]
        [AllowAnonymous]
        public async Task<IActionResult> TeamsInbound(CancellationToken ct = default)
        {
            var correlationId = ResolveCorrelationId();
            string raw;
            using (var reader = new StreamReader(Request.Body, Encoding.UTF8))
                raw = await reader.ReadToEndAsync(ct);

            if (string.IsNullOrWhiteSpace(raw))
                return BadRequest(TeamsMessage("Empty request body."));

            // Fail-closed HMAC validation for Teams Outgoing Webhooks. The signature is a
            // base64 HMAC-SHA256 of the raw UTF-8 body keyed with the shared secret.
            var secret = GetFirstReal(
                _config["Teams:OutgoingWebhookSecret"],
                Environment.GetEnvironmentVariable("TEAMS_OUTGOING_WEBHOOK_SECRET"));
            if (!string.IsNullOrEmpty(secret))
            {
                var authHeader = Request.Headers["Authorization"].ToString();
                if (!TeamsHmacValid(authHeader, raw, secret))
                {
                    _logger.LogWarning("{CorrelationId} Teams inbound rejected: HMAC invalid (fail-closed)", correlationId);
                    return Unauthorized(TeamsMessage("Unauthorized: invalid request signature."));
                }
            }

            try
            {
                using var doc = JsonDocument.Parse(raw);
                var root = doc.RootElement;
                var text = ExtractTeamsText(root);
                var fromName = root.TryGetProperty("from", out var from)
                    && from.TryGetProperty("name", out var fn) ? fn.GetString() : null;
                var conversationId = root.TryGetProperty("conversation", out var conv)
                    && conv.TryGetProperty("id", out var cid) ? cid.GetString() : null;

                if (string.IsNullOrWhiteSpace(text))
                    return Ok(TeamsMessage("No command text found. Try `@<agent> <command> [args]`."));

                var (agent, command, args) = ParseFleetCommand(text);

                // Always republish the inbound message onto the teams-events bus for observers.
                await _eventPublisher.PublishAsync(TeamsEventsTopic, new
                {
                    correlationId,
                    source = "teams.inbound",
                    fromName,
                    conversationId,
                    text,
                    resolvedAgent = agent?.ShortName,
                    command,
                    receivedAt = DateTime.UtcNow
                }, ct);

                if (agent is null)
                {
                    return Ok(TeamsMessage(
                        $"No fleet agent matched. Addressable agents: {string.Join(", ", _fleetRegistry.Agents.Take(8).Select(a => a.ShortName))}…"));
                }

                var dispatch = await DispatchToFleetAsync(agent, command, args, "teams", correlationId, fromName, ct);

                return Ok(TeamsMessage(
                    $"✅ Dispatched `{command}` to **{agent.DisplayName}** (`{agent.ShortName}`). "
                    + $"correlationId `{correlationId}` → topics: {string.Join(", ", dispatch.Topics)}"));
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "{CorrelationId} Teams inbound processing failed", correlationId);
                await PublishErrorAsync("UNHANDLED_EXCEPTION", ex.Message, correlationId, ct);
                return StatusCode(500, TeamsMessage("Internal error. Error event published."));
            }
        }

        /// <summary>
        /// Direct fleet inbound command callback. Resolves the target agent and dispatches the
        /// command onto <c>korenet-fleet-commands</c> plus the agent's domain topic.
        /// </summary>
        [HttpPost("fleet/inbound")]
        [Authorize]
        public async Task<IActionResult> FleetInbound(
            [FromBody] FleetInboundRequest request,
            CancellationToken ct = default)
        {
            var correlationId = string.IsNullOrWhiteSpace(request?.CorrelationId)
                ? ResolveCorrelationId()
                : request!.CorrelationId!;

            if (request is null || string.IsNullOrWhiteSpace(request.Agent) || string.IsNullOrWhiteSpace(request.Command))
                return BadRequest(new { correlationId, error = "agent and command are required" });

            var agent = ResolveAgent(request.Agent);
            if (agent is null)
                return NotFound(new { correlationId, error = $"Unknown fleet agent '{request.Agent}'" });

            try
            {
                var dispatch = await DispatchToFleetAsync(
                    agent, request.Command, request.Args ?? new Dictionary<string, object>(),
                    "fleet-api", correlationId, request.ActorDisplayName, ct);

                return Accepted(new
                {
                    correlationId,
                    agent = agent.ShortName,
                    agentId = agent.AgentId,
                    command = request.Command,
                    dispatchedTopics = dispatch.Topics,
                    status = "DISPATCHED",
                    timestamp = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "{CorrelationId} Fleet inbound dispatch failed", correlationId);
                await PublishErrorAsync("UNHANDLED_EXCEPTION", ex.Message, correlationId, ct);
                return StatusCode(500, new { correlationId, error = "Fleet dispatch error. Error event published." });
            }
        }

        // ---- helpers ------------------------------------------------------------------

        private async Task<(IReadOnlyList<string> Topics, FleetAgentEntry Agent)> DispatchToFleetAsync(
            FleetAgentEntry agent,
            string command,
            object args,
            string channel,
            string correlationId,
            string? actor,
            CancellationToken ct)
        {
            var topics = new List<string> { FleetCommandsTopic };
            var payload = new
            {
                correlationId,
                channel,
                actor,
                agentId = agent.AgentId,
                agent = agent.ShortName,
                command,
                args,
                issuedAt = DateTime.UtcNow
            };

            await _eventPublisher.PublishAsync(FleetCommandsTopic, payload, ct);

            // Also fan out onto the agent's first domain topic so the addressed agent's
            // own consumer picks it up without a registry round-trip.
            var domainTopic = agent.DomainTopics?.FirstOrDefault();
            if (!string.IsNullOrWhiteSpace(domainTopic))
            {
                await _eventPublisher.PublishAsync(domainTopic, payload, ct);
                topics.Add(domainTopic);
            }

            _logger.LogInformation(
                "{CorrelationId} fleet dispatch agent={Agent} command={Command} topics={Topics}",
                correlationId, agent.ShortName, command, string.Join(",", topics));

            return (topics, agent);
        }

        private FleetAgentEntry? ResolveAgent(string token)
        {
            var t = token.Trim().TrimStart('@').ToLowerInvariant();
            return _fleetRegistry.Agents.FirstOrDefault(a =>
                       string.Equals(a.ShortName, t, StringComparison.OrdinalIgnoreCase)
                       || string.Equals(a.AgentId, t, StringComparison.OrdinalIgnoreCase))
                   ?? _fleetRegistry.Agents.FirstOrDefault(a =>
                       a.DisplayName.Replace(" ", "").Equals(t.Replace(" ", ""), StringComparison.OrdinalIgnoreCase));
        }

        private (FleetAgentEntry? Agent, string Command, Dictionary<string, object> Args) ParseFleetCommand(string text)
        {
            var parts = text.Trim().Split(' ', StringSplitOptions.RemoveEmptyEntries);
            FleetAgentEntry? agent = null;
            var index = 0;
            if (parts.Length > 0)
            {
                agent = ResolveAgent(parts[0]);
                if (agent is not null) index = 1;
            }

            var command = parts.Length > index ? parts[index] : "status";
            var rest = parts.Skip(index + 1).ToArray();
            var args = new Dictionary<string, object> { ["raw"] = string.Join(' ', rest) };
            return (agent, command, args);
        }

        private static string? ExtractTeamsText(JsonElement root)
        {
            if (root.TryGetProperty("text", out var t) && t.ValueKind == JsonValueKind.String)
                return CleanMentions(t.GetString());
            // Action.Submit payloads carry a "value" object.
            if (root.TryGetProperty("value", out var v) && v.ValueKind == JsonValueKind.Object)
            {
                if (v.TryGetProperty("command", out var c) && c.ValueKind == JsonValueKind.String)
                    return c.GetString();
                if (v.TryGetProperty("text", out var vt) && vt.ValueKind == JsonValueKind.String)
                    return CleanMentions(vt.GetString());
            }
            return null;
        }

        private static string? CleanMentions(string? text)
        {
            if (string.IsNullOrEmpty(text)) return text;
            // Strip Teams <at>mention</at> tags but keep the inner handle.
            return System.Text.RegularExpressions.Regex
                .Replace(text, "<at>(.*?)</at>", "$1")
                .Trim();
        }

        private static bool TeamsHmacValid(string authHeader, string body, string secret)
        {
            if (string.IsNullOrWhiteSpace(authHeader)) return false;
            // Header form: "HMAC <base64sig>".
            var provided = authHeader.StartsWith("HMAC ", StringComparison.OrdinalIgnoreCase)
                ? authHeader.Substring(5).Trim()
                : authHeader.Trim();
            try
            {
                var key = Convert.FromBase64String(secret);
                using var hmac = new HMACSHA256(key);
                var computed = Convert.ToBase64String(hmac.ComputeHash(Encoding.UTF8.GetBytes(body)));
                return FixedTimeEquals(provided, computed);
            }
            catch (FormatException)
            {
                // Secret is not base64 — treat it as a raw UTF-8 key.
                using var hmac = new HMACSHA256(Encoding.UTF8.GetBytes(secret));
                var computed = Convert.ToBase64String(hmac.ComputeHash(Encoding.UTF8.GetBytes(body)));
                return FixedTimeEquals(provided, computed);
            }
        }

        private static bool FixedTimeEquals(string? a, string? b)
        {
            if (a is null || b is null) return false;
            var ba = Encoding.UTF8.GetBytes(a);
            var bb = Encoding.UTF8.GetBytes(b);
            return CryptographicOperations.FixedTimeEquals(ba, bb);
        }

        private string ResolveCorrelationId() =>
            Request.Headers.TryGetValue("X-Correlation-Id", out var cid) && !string.IsNullOrWhiteSpace(cid)
                ? cid.ToString()
                : Guid.NewGuid().ToString();

        private async Task PublishErrorAsync(string code, string message, string correlationId, CancellationToken ct)
        {
            try
            {
                await _eventPublisher.PublishAsync(InfraErrorsTopic, new
                {
                    correlationId,
                    severity = "HIGH",
                    topic = InfraErrorsTopic,
                    source = "mcp-inbound-comms",
                    timestamp = DateTime.UtcNow,
                    error = new { code, message, category = "infrastructure" },
                    context = new { component = nameof(InboundCommsController) }
                }, ct);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "{CorrelationId} failed to publish error event", correlationId);
            }
        }

        private static object TeamsMessage(string text) => new { type = "message", text };

        private static string? GetFirstReal(params string?[] values)
        {
            foreach (var v in values)
            {
                if (string.IsNullOrWhiteSpace(v)) continue;
                var trimmed = v.Trim();
                if (trimmed.StartsWith("#{", StringComparison.Ordinal)
                    || trimmed.StartsWith("${", StringComparison.Ordinal)
                    || trimmed.Equals("placeholder", StringComparison.OrdinalIgnoreCase))
                    continue;
                return trimmed;
            }
            return null;
        }
    }

    public sealed record FleetInboundRequest(
        string Agent,
        string Command,
        Dictionary<string, object>? Args = null,
        string? ActorDisplayName = null,
        string? CorrelationId = null);
}
