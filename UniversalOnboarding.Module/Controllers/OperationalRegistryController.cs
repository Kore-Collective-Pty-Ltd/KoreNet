using System.Text.Json.Nodes;
using Microsoft.AspNetCore.Mvc;
using UniversalOnboarding.Module.Services;

namespace UniversalOnboarding.Module.Controllers;

/// <summary>
/// Operational registries API (§2) — generic upsert/read surface over the ten
/// §2 systems of record (notifications, sla-definitions, support-cases,
/// integrations, configuration, documents, credentials, certificates, roles,
/// permissions) plus the notification send and certificate expiry-sweep
/// operations. Unknown registry names fail closed. Actor identity flows via
/// X-Kore-Actor header (fleet JWT terminates at ingress).
/// </summary>
[ApiController]
[Route("api/registries")]
public class OperationalRegistryController : ControllerBase
{
    private readonly OperationalRegistryService _svc;

    public OperationalRegistryController(OperationalRegistryService svc) => _svc = svc;

    private string Actor => Request.Headers["X-Kore-Actor"].FirstOrDefault() ?? "anonymous";

    /// <summary>GET /api/registries — registry names, mapped tables and row counts.</summary>
    [HttpGet]
    public async Task<IActionResult> Registries(CancellationToken ct)
        => Ok(await _svc.SummariesAsync(ct));

    /// <summary>GET /api/registries/{name}?tenantId=&amp;take= — list rows of one registry.</summary>
    [HttpGet("{name}")]
    public async Task<IActionResult> List(string name, [FromQuery] string? tenantId,
        [FromQuery] int take = 100, CancellationToken ct = default)
    {
        try
        {
            return Ok(await _svc.ListAsync(name, tenantId, take, ct));
        }
        catch (ArgumentException ex)
        {
            return BadRequest(new { errors = ex.Message });
        }
    }

    /// <summary>GET /api/registries/{name}/{id} — one row by primary key.</summary>
    [HttpGet("{name}/{id:guid}")]
    public async Task<IActionResult> Get(string name, Guid id, CancellationToken ct)
    {
        try
        {
            var item = await _svc.GetAsync(name, id, ct);
            return item is null ? NotFound() : Ok(item);
        }
        catch (ArgumentException ex)
        {
            return BadRequest(new { errors = ex.Message });
        }
    }

    /// <summary>
    /// POST /api/registries/{name} — upsert. Insert when the primary key is
    /// absent, patch-merge the payload-present fields otherwise. The
    /// 'configuration' registry appends a new version instead of updating.
    /// </summary>
    [HttpPost("{name}")]
    public async Task<IActionResult> Upsert(string name, [FromBody] JsonObject? payload, CancellationToken ct)
    {
        try
        {
            return Ok(await _svc.UpsertAsync(name, payload ?? new JsonObject(), Actor, ct));
        }
        catch (ArgumentException ex)
        {
            return BadRequest(new { errors = ex.Message });
        }
    }

    /// <summary>
    /// POST /api/registries/notifications/{id}/send — attempt delivery of a
    /// QUEUED notification: delivered=true → SENT, delivered=false →
    /// FAILED with attempts incremented. SUPPRESSED is terminal.
    /// </summary>
    [HttpPost("notifications/{id:guid}/send")]
    public async Task<IActionResult> Send(Guid id, [FromBody] SendBody? body, CancellationToken ct)
    {
        try
        {
            return Ok(await _svc.SendAsync(id, body?.Delivered ?? true, body?.Error, Actor, ct));
        }
        catch (InvalidOperationException ex)
        {
            return Conflict(new { errors = ex.Message });
        }
    }

    /// <summary>
    /// POST /api/registries/certificates/sweep — recompute expiry state for all
    /// live certificates: not_after &lt; now → EXPIRED, &lt; 30 days → EXPIRING.
    /// </summary>
    [HttpPost("certificates/sweep")]
    public async Task<IActionResult> Sweep(CancellationToken ct)
        => Ok(await _svc.MarkExpiredSweepAsync(Actor, ct));

    /// <summary>Delivery outcome for POST …/notifications/{id}/send; defaults to delivered.</summary>
    public record SendBody(bool Delivered = true, string? Error = null);
}
