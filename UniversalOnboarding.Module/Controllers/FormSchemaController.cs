using System.Text.Json.Nodes;
using Microsoft.AspNetCore.Mvc;
using UniversalOnboarding.Module.Services;

namespace UniversalOnboarding.Module.Controllers;

/// <summary>
/// Form-schema API (§54 — Configuration-as-Data). One structured field model
/// per onboarding kind serves the portal renderer (schema + ui-hints) AND the
/// backend payload validator — no parallel UI-only models. Read-only surface:
/// no state changes, no persistence, hence no audit writes.
/// </summary>
[ApiController]
[Route("api/forms")]
public class FormSchemaController : ControllerBase
{
    private readonly FormSchemaService _svc;

    public FormSchemaController(FormSchemaService svc) => _svc = svc;

    public record ValidateBody(JsonObject? Payload);

    /// <summary>GET /forms — every onboardable kind with section/field/required counts.</summary>
    [HttpGet]
    public async Task<IActionResult> List(CancellationToken ct)
        => Ok(await _svc.ListKindsAsync(ct));

    /// <summary>
    /// GET /forms/{kind}/schema — full field model (JSON-Schema fragments + UI
    /// hints) plus a content checksum the portal can use for cache-busting.
    /// </summary>
    [HttpGet("{kind}/schema")]
    public async Task<IActionResult> Schema(string kind, CancellationToken ct)
    {
        var schema = await _svc.GetSchemaAsync(kind, ct);
        return schema is null
            ? NotFound(new { error = $"unknown onboarding kind '{kind}'" })
            : Ok(schema);
    }

    /// <summary>GET /forms/{kind}/ui-hints — condensed layout hints for the portal renderer.</summary>
    [HttpGet("{kind}/ui-hints")]
    public async Task<IActionResult> UiHints(string kind, CancellationToken ct)
    {
        var hints = await _svc.UiHintsAsync(kind, ct);
        return hints is null
            ? NotFound(new { error = $"unknown onboarding kind '{kind}'" })
            : Ok(hints);
    }

    /// <summary>
    /// POST /forms/{kind}/validate — validate a draft/submission payload against
    /// the SAME schema the portal renders. Always 200 for a known kind; field
    /// errors ride in the { valid, errors[] } body.
    /// </summary>
    [HttpPost("{kind}/validate")]
    public async Task<IActionResult> Validate(string kind, [FromBody] ValidateBody? body, CancellationToken ct)
    {
        var result = await _svc.ValidatePayloadAsync(kind, body?.Payload, ct);
        return result is null
            ? NotFound(new { error = $"unknown onboarding kind '{kind}'" })
            : Ok(result);
    }
}
