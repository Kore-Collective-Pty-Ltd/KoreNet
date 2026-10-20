using Microsoft.AspNetCore.Mvc;
using UniversalOnboarding.Module.Services;

namespace UniversalOnboarding.Module.Controllers;

/// <summary>Registry read surface — templates, capabilities, modules, policies, jurisdictions (§53).</summary>
[ApiController]
[Route("api")]
public class RegistriesController : ControllerBase
{
    private readonly RegistryQueryService _registry;

    public RegistriesController(RegistryQueryService registry) => _registry = registry;

    /// <summary>GET /templates — template catalogue (§10–§11).</summary>
    [HttpGet("templates")]
    public async Task<IActionResult> Templates([FromQuery] string? category,
        [FromQuery] string? status, CancellationToken ct)
        => Ok(await _registry.ListTemplatesAsync(category, status, ct));

    /// <summary>GET /templates/{key}.</summary>
    [HttpGet("templates/{key}")]
    public async Task<IActionResult> Template(string key, CancellationToken ct)
    {
        var t = await _registry.GetTemplateAsync(key, ct);
        return t is null ? NotFound() : Ok(t);
    }

    /// <summary>GET /capabilities — Capability Registry (§12).</summary>
    [HttpGet("capabilities")]
    public async Task<IActionResult> Capabilities(CancellationToken ct)
        => Ok(await _registry.ListCapabilitiesAsync(ct));

    /// <summary>GET /modules — Module Registry (§13).</summary>
    [HttpGet("modules")]
    public async Task<IActionResult> Modules([FromQuery] string? category,
        [FromQuery] string? status, CancellationToken ct)
        => Ok(await _registry.ListModulesAsync(category, status, ct));

    /// <summary>GET /policies — policy-as-code registry (§31).</summary>
    [HttpGet("policies")]
    public async Task<IActionResult> Policies([FromQuery] string? phase, CancellationToken ct)
        => Ok(await _registry.ListPoliciesAsync(phase, ct));

    /// <summary>GET /jurisdictions — jurisdiction packs (§32).</summary>
    [HttpGet("jurisdictions")]
    public async Task<IActionResult> Jurisdictions(CancellationToken ct)
        => Ok(await _registry.ListJurisdictionsAsync(ct));
}
