using System.Collections.Concurrent;
using System.Text.Json;
using Common.Fabric.Security;
using ControlPlaneEvents.Models;
using ControlPlaneEvents.Publisher;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace KoreOrchestrator.Module.Controllers;

/// <summary>
/// Machine-facing orchestration hooks for Logic App control-plane responders
/// (e.g. la-drift-breach: POST /orchestrator/reconcile after a DRIFT_BREACH,
/// once settlement has been paused via KoreAegis).
///
/// Authentication is the fleet webhook signature contract
/// (X-Webhook-Signature, GENESIS_WEBHOOK_SECRET) — the Logic App HTTP action
/// sends no JWT, so [RequireWebhookSignature] is the gate and the endpoint
/// fails closed when the secret is absent.
///
/// Scope: this endpoint REQUESTS a reconciliation pass by emitting the
/// canonical RECONCILIATION_REQUESTED control-plane event. It performs no
/// financial execution — settlement honour/correction paths remain behind
/// the governed runbook and operator gates.
/// </summary>
[ApiController]
[Route("orchestrator")]
[AllowAnonymous]
public sealed class OrchestratorReconcileController : ControllerBase
{
    /// <summary>Idempotency window for duplicate reconcile requests (per correlationId).</summary>
    private static readonly ConcurrentDictionary<string, (string ReconcileId, DateTimeOffset At)> _recent
        = new(StringComparer.OrdinalIgnoreCase);

    private static readonly TimeSpan DedupeWindow = TimeSpan.FromMinutes(15);

    private readonly IControlPlaneEventPublisher _controlPlane;
    private readonly ILogger<OrchestratorReconcileController> _logger;

    public OrchestratorReconcileController(
        IControlPlaneEventPublisher controlPlane,
        ILogger<OrchestratorReconcileController> logger)
    {
        _controlPlane = controlPlane;
        _logger = logger;
    }

    /// <summary>
    /// Request a reconciliation pass. Idempotent on correlationId within the
    /// dedupe window — a repeated request returns the original reconcileId
    /// without emitting a second control-plane event.
    /// </summary>
    [HttpPost("reconcile")]
    [RequireWebhookSignature]
    public async Task<IActionResult> Reconcile([FromBody] JsonElement body, CancellationToken ct)
    {
        var correlationId = body.TryGetProperty("correlationId", out var cid) ? cid.GetString() : null;
        if (string.IsNullOrWhiteSpace(correlationId))
            return BadRequest(new { error = "correlationId is required" });

        var reason = body.TryGetProperty("reason", out var r) ? r.GetString() : null;
        if (string.IsNullOrWhiteSpace(reason))
            return BadRequest(new { correlationId, error = "reason is required" });

        var source = body.TryGetProperty("source", out var s) && !string.IsNullOrWhiteSpace(s.GetString())
            ? s.GetString()!
            : "logic-apps";

        PruneExpired();

        var dedupeKey = $"{correlationId}:{reason}";
        if (_recent.TryGetValue(dedupeKey, out var prior))
        {
            _logger.LogInformation(
                "{CorrelationId} reconcile deduped — prior request {ReconcileId} at {At}",
                correlationId, prior.ReconcileId, prior.At);
            return Ok(new
            {
                correlationId,
                reconcileId = prior.ReconcileId,
                status = "RECONCILE_ALREADY_REQUESTED",
                deduplicated = true,
                timestamp = DateTime.UtcNow
            });
        }

        var reconcileId = $"REC-{Guid.NewGuid():N}"[..20];

        try
        {
            await _controlPlane.PublishAsync(
                ControlPlaneEventTypes.ReconciliationRequested,
                correlationId,
                "KoreOrchestrator",
                "HIGH",
                payload: new
                {
                    reconcileId,
                    reason,
                    requestedBy = source,
                    settlementPausedExpected = true,
                    scope = "post-drift-breach"
                },
                evidenceRefs: new[] { $"webhook:{source}", $"correlationId:{correlationId}" },
                ct);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex,
                "{CorrelationId} reconcile event publish FAILED reason={Reason}", correlationId, reason);
            return StatusCode(502, new
            {
                correlationId,
                reconcileId,
                error = "control_plane_publish_failed"
            });
        }

        _recent[dedupeKey] = (reconcileId, DateTimeOffset.UtcNow);

        _logger.LogInformation(
            "{CorrelationId} reconcile requested reconcileId={ReconcileId} reason={Reason} source={Source}",
            correlationId, reconcileId, reason, source);

        return Accepted(new
        {
            correlationId,
            reconcileId,
            status = "RECONCILE_REQUESTED",
            deduplicated = false,
            timestamp = DateTime.UtcNow
        });
    }

    private static void PruneExpired()
    {
        var cutoff = DateTimeOffset.UtcNow - DedupeWindow;
        foreach (var kvp in _recent)
        {
            if (kvp.Value.At < cutoff)
                _recent.TryRemove(kvp.Key, out _);
        }
    }
}
