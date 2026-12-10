using System;
using System.Collections.Concurrent;
using System.Linq;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace KoreNet.API.Controllers
{
    /// <summary>
    /// Registration endpoint for regional edge-node liveness.
    ///
    /// Edge nodes post here before they are admitted to any governed execution path.
    /// The payload is operational telemetry only: it contains no bank credential,
    /// payment instruction, ledger mutation, or authority to transact. The central
    /// edge observer intentionally treats anonymous posts as unverified liveness;
    /// admission and execution remain separate governed decisions.
    /// </summary>
    [ApiController]
    [Route("api/v1/edge")]
    public sealed class EdgeHeartbeatController : ControllerBase
    {
        private static readonly ConcurrentDictionary<string, EdgeHeartbeatState> Heartbeats =
            new(StringComparer.OrdinalIgnoreCase);

        /// <summary>
        /// Record an edge heartbeat. This endpoint is deliberately anonymous because
        /// the current edge-node client has no central service credential; accepting
        /// the heartbeat does not authenticate the node for execution. The response
        /// and read model both carry <c>unverified=true</c> so operators cannot mistake
        /// connectivity for admitted identity.
        /// </summary>
        [HttpPost("heartbeat")]
        [AllowAnonymous]
        public IActionResult RecordHeartbeat([FromBody] EdgeHeartbeatRequest request)
        {
            if (request is null
                || string.IsNullOrWhiteSpace(request.NodeId)
                || string.IsNullOrWhiteSpace(request.BankCode))
            {
                return BadRequest(new
                {
                    accepted = false,
                    error = "nodeId and bankCode are required"
                });
            }

            var nodeId = request.NodeId.Trim();
            if (nodeId.Length > 128 || request.BankCode.Trim().Length > 32)
            {
                return BadRequest(new
                {
                    accepted = false,
                    error = "nodeId or bankCode exceeds the supported length"
                });
            }

            var now = DateTimeOffset.UtcNow;
            var state = Heartbeats.AddOrUpdate(
                nodeId,
                _ => new EdgeHeartbeatState
                {
                    NodeId = nodeId,
                    BankCode = request.BankCode.Trim(),
                    Version = request.Version ?? string.Empty,
                    FirstSeenAt = now,
                    LastHeartbeatAt = now,
                    ReportedTimestamp = request.Timestamp,
                    HeartbeatCount = 1,
                    Unverified = true
                },
                (_, prior) => new EdgeHeartbeatState
                {
                    NodeId = nodeId,
                    BankCode = request.BankCode.Trim(),
                    Version = request.Version ?? prior.Version,
                    FirstSeenAt = prior.FirstSeenAt,
                    LastHeartbeatAt = now,
                    ReportedTimestamp = request.Timestamp,
                    HeartbeatCount = prior.HeartbeatCount + 1,
                    Unverified = true
                });

            return Accepted(new
            {
                accepted = true,
                state.NodeId,
                state.BankCode,
                state.LastHeartbeatAt,
                state.HeartbeatCount,
                unverified = true,
                executionAuthorityGranted = false
            });
        }

        /// <summary>Read-only snapshot used by operators to verify edge registration.</summary>
        [HttpGet("heartbeats")]
        [Authorize(Policy = "ServiceCaller")]
        public IActionResult GetHeartbeats()
        {
            var now = DateTimeOffset.UtcNow;
            var entries = Heartbeats.Values
                .OrderBy(static h => h.NodeId, StringComparer.OrdinalIgnoreCase)
                .Select(h => new
                {
                    h.NodeId,
                    h.BankCode,
                    h.Version,
                    h.FirstSeenAt,
                    h.LastHeartbeatAt,
                    h.ReportedTimestamp,
                    h.HeartbeatCount,
                    ageSeconds = (now - h.LastHeartbeatAt).TotalSeconds,
                    unverified = h.Unverified,
                    executionAuthorityGranted = false
                })
                .ToArray();

            return Ok(new
            {
                count = entries.Length,
                heartbeats = entries,
                timestamp = now
            });
        }

        public sealed class EdgeHeartbeatRequest
        {
            public string? NodeId { get; set; }
            public string? BankCode { get; set; }
            public DateTimeOffset Timestamp { get; set; }
            public string? Version { get; set; }
        }

        private sealed class EdgeHeartbeatState
        {
            public required string NodeId { get; init; }
            public required string BankCode { get; init; }
            public required string Version { get; init; }
            public required DateTimeOffset FirstSeenAt { get; init; }
            public required DateTimeOffset LastHeartbeatAt { get; init; }
            public DateTimeOffset ReportedTimestamp { get; init; }
            public int HeartbeatCount { get; init; }
            public bool Unverified { get; init; }
        }
    }
}
