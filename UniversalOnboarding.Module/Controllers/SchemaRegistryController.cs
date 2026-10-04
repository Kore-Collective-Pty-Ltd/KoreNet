using System.Text.Json.Nodes;
using Microsoft.AspNetCore.Mvc;
using UniversalOnboarding.Module.Services;

namespace UniversalOnboarding.Module.Controllers;

/// <summary>
/// Schema Registry API (§52) — registration, lookup, instance validation,
/// deprecation, and canonical seeding of versioned JSON Schema contracts.
/// Actor identity flows via X-Kore-Actor header.
/// </summary>
[ApiController]
[Route("api/schemas")]
public class SchemaRegistryController : ControllerBase
{
    private readonly SchemaRegistryService _svc;
    private readonly ILogger<SchemaRegistryController> _logger;

    public SchemaRegistryController(SchemaRegistryService svc, ILogger<SchemaRegistryController> logger)
    {
        _svc = svc; _logger = logger;
    }

    private string Actor => Request.Headers["X-Kore-Actor"].FirstOrDefault() ?? "anonymous";

    /// <summary>Accepts the schema/instance either as an embedded JSON object or a JSON string.</summary>
    private static string? Document(JsonNode? node) => node switch
    {
        null => null,
        JsonValue v when v.TryGetValue<string>(out var s) => s,
        _ => node.ToJsonString()
    };

    public record RegisterBody(string Key, string Domain, JsonNode? Schema,
        string? Compatibility, bool Draft = false);
    public record ValidateBody(JsonNode? Instance, int? Version);

    /// <summary>POST /schemas — register the next version; gated by the declared compatibility mode.</summary>
    [HttpPost]
    public async Task<IActionResult> Register([FromBody] RegisterBody body, CancellationToken ct)
    {
        var schema = Document(body.Schema);
        if (schema is null)
            return BadRequest(new { error = "schema document is required" });
        try
        {
            var entity = await _svc.RegisterAsync(
                body.Key, body.Domain, schema, body.Compatibility ?? "backward",
                Actor, body.Draft, ct);
            return Created($"/api/schemas/{entity.SchemaKey}?version={entity.Version}", entity);
        }
        catch (ArgumentException ex) { return BadRequest(new { error = ex.Message }); }
    }

    /// <summary>GET /schemas?domain= — list registered schema versions.</summary>
    [HttpGet]
    public async Task<IActionResult> List([FromQuery] string? domain, CancellationToken ct)
    {
        try { return Ok(await _svc.ListAsync(domain, ct)); }
        catch (ArgumentException ex) { return BadRequest(new { error = ex.Message }); }
    }

    /// <summary>GET /schemas/{key}?version= — latest PUBLISHED (or exact version).</summary>
    [HttpGet("{key}")]
    public async Task<IActionResult> Get(string key, [FromQuery] int? version, CancellationToken ct)
    {
        var s = await _svc.GetAsync(key, version, ct);
        return s is null ? NotFound() : Ok(s);
    }

    /// <summary>POST /schemas/{key}/validate — validate a payload instance against the stored schema.</summary>
    [HttpPost("{key}/validate")]
    public async Task<IActionResult> Validate(string key, [FromBody] ValidateBody body, CancellationToken ct)
    {
        var instance = Document(body.Instance);
        if (instance is null)
            return BadRequest(new { error = "instance document is required" });
        try
        {
            return Ok(await _svc.ValidateInstanceAsync(key, instance, body.Version, ct));
        }
        catch (ArgumentException ex) { return BadRequest(new { error = ex.Message }); }
        catch (KeyNotFoundException ex) { return NotFound(new { error = ex.Message }); }
    }

    /// <summary>POST /schemas/seed — idempotent upsert of the canonical v1 schema catalogue.</summary>
    [HttpPost("seed")]
    public async Task<IActionResult> Seed(CancellationToken ct)
        => Ok(await _svc.SeedCanonicalAsync(Actor, ct));

    /// <summary>POST /schemas/{key}/deprecate?version= — PUBLISHED → DEPRECATED.</summary>
    [HttpPost("{key}/deprecate")]
    public async Task<IActionResult> Deprecate(string key, [FromQuery] int version, CancellationToken ct)
    {
        try
        {
            return Ok(await _svc.DeprecateAsync(key, version, Actor, ct));
        }
        catch (ArgumentException ex) { return BadRequest(new { error = ex.Message }); }
        catch (KeyNotFoundException ex) { return NotFound(new { error = ex.Message }); }
        catch (InvalidOperationException ex) { return Conflict(new { error = ex.Message }); }
    }
}
