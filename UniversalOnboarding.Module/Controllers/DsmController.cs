using System.Text.Json.Nodes;
using Microsoft.AspNetCore.Mvc;
using UniversalOnboarding.Module.Engines;
using UniversalOnboarding.Module.Services;

namespace UniversalOnboarding.Module.Controllers;

/// <summary>
/// DSM API (§53): generate / validate / approve / plan / apply / get / history / diff.
/// The DSM is the mandatory provisioning contract — nothing provisions outside it (§5).
/// </summary>
[ApiController]
[Route("api/dsm")]
public class DsmController : ControllerBase
{
    private readonly DsmService _dsm;

    public DsmController(DsmService dsm) => _dsm = dsm;

    private string Actor => Request.Headers["X-Kore-Actor"].FirstOrDefault() ?? "anonymous";

    /// <summary>POST /dsm/{onboardingId}/generate — compose manifest from resolved template+modules.</summary>
    [HttpPost("{onboardingId}/generate")]
    public async Task<IActionResult> Generate(string onboardingId, CancellationToken ct)
        => Ok(await _dsm.GenerateAsync(onboardingId, Actor, ct));

    /// <summary>POST /dsm/{dsmId}/validate — structural + MSSQL + policy validation → PENDING_APPROVAL.</summary>
    [HttpPost("{dsmId:guid}/validate")]
    public async Task<IActionResult> Validate(Guid dsmId, CancellationToken ct)
    {
        var (entity, errors) = await _dsm.ValidateAsync(dsmId, Actor, ct);
        return Ok(new { entity.DsmId, entity.State, valid = errors.Count == 0, errors });
    }

    /// <summary>POST /dsm/{dsmId}/approve — one approval-chain stage decision (§33).</summary>
    [HttpPost("{dsmId:guid}/approve")]
    public async Task<IActionResult> Approve(Guid dsmId, [FromBody] ApproveBody body, CancellationToken ct)
        => Ok(await _dsm.ApproveAsync(dsmId, body.Stage, Actor, body.Decision, body.Reason, body.Signature, ct));

    /// <summary>POST /dsm/{dsmId}/plan — PLAN before APPLY + pre-flight (§34–§35).</summary>
    [HttpPost("{dsmId:guid}/plan")]
    public async Task<IActionResult> Plan(Guid dsmId, CancellationToken ct)
        => Ok(await _dsm.PlanAsync(dsmId, Actor, ct: ct));

    /// <summary>POST /dsm/plans/{planId}/apply — Sovereign Control Plane handoff (§36).</summary>
    [HttpPost("plans/{planId:guid}/apply")]
    public async Task<IActionResult> Apply(Guid planId, CancellationToken ct)
        => Ok(await _dsm.ApplyAsync(planId, Actor, ct));

    /// <summary>POST /dsm/plans/{planId}/complete — control-plane applied callback.</summary>
    [HttpPost("plans/{planId:guid}/complete")]
    public async Task<IActionResult> CompleteApply(Guid planId, CancellationToken ct)
        => Ok(await _dsm.CompleteApplyAsync(planId, Actor, ct));

    /// <summary>GET /dsm/{id} — accepts DSM guid, onboarding id, or tenant id (latest).</summary>
    [HttpGet("{id}")]
    public async Task<IActionResult> Get(string id, CancellationToken ct)
    {
        if (Guid.TryParse(id, out var guid))
        {
            var dsm = await _dsm.GetDsmAsync(guid, ct);
            return dsm is null ? NotFound() : Ok(dsm);
        }
        var current = await _dsm.CurrentAsync(id, ct);
        return current is null ? NotFound() : Ok(current);
    }

    /// <summary>GET /dsm/{id}/history — version lineage (§26).</summary>
    [HttpGet("{id}/history")]
    public async Task<IActionResult> History(string id, CancellationToken ct)
        => Ok(await _dsm.HistoryAsync(id, ct));

    /// <summary>GET /dsm/diff?from={guid}&to={guid} — ADD/CHANGE/REMOVE/IMPACT (§27).</summary>
    [HttpGet("diff")]
    public async Task<IActionResult> Diff([FromQuery] Guid from, [FromQuery] Guid to, CancellationToken ct)
        => Ok(await _dsm.DiffAsync(from, to, ct));

    /// <summary>POST /dsm/{dsmId}/version — change-managed vNext (§40).</summary>
    [HttpPost("{dsmId:guid}/version")]
    public async Task<IActionResult> NewVersion(Guid dsmId, [FromBody] VersionBody body, CancellationToken ct)
        => Ok(await _dsm.NewVersionAsync(dsmId, body.Patch ?? new JsonObject(),
            Actor, body.ChangeTicket, body.Reason, body.Major, ct));

    public record ApproveBody(string Stage, string Decision, string? Reason, string? Signature);
    public record VersionBody(JsonObject? Patch, string ChangeTicket, string Reason, bool Major);
}
