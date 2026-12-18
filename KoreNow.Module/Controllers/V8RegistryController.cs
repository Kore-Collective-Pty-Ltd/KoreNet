using Microsoft.AspNetCore.Mvc;
using KoreNow.Module.Services;

namespace KoreNow.Module.Controllers;

/// <summary>
/// v8 declared-spec registry surface — global bank registry, payment rails,
/// asset universality, compliance god-mode and onboarding tiers as declared
/// in config/korenow/korenow-system.v8.yaml (source: "declared").
/// </summary>
[ApiController]
[Route("v8/registry")]
public sealed class V8RegistryController : ControllerBase
{
    private const string Spec = "korenow/korenow-system.v8";
    private const string Root = "KoreNowSystem";

    private readonly IKoreNowSpecProvider _specs;

    public V8RegistryController(IKoreNowSpecProvider specs) => _specs = specs;

    /// <summary>Global bank registry — optionally filtered to one region key.</summary>
    [HttpGet("banks")]
    public IActionResult GetBanks([FromQuery] string? region)
    {
        var registry = _specs.GetSection(Spec, $"{Root}.GlobalBankRegistry");
        if (registry == null) return V8Envelope.SpecUnavailable(Spec);

        if (string.IsNullOrWhiteSpace(region))
            return Ok(V8Envelope.Ok(registry, V8Envelope.SourceDeclared, "GLOBAL-BANK-REGISTRY", Request));

        var section = _specs.GetSection(Spec, $"{Root}.GlobalBankRegistry.{region}");
        if (section == null)
            return NotFound(new { error = $"region not in registry: {region}" });
        return Ok(V8Envelope.Ok(section, V8Envelope.SourceDeclared, $"GLOBAL-BANK-REGISTRY:{region}", Request));
    }

    /// <summary>Global payment rails — real-time systems, next-gen protocols, settlement speeds.</summary>
    [HttpGet("rails")]
    public IActionResult GetRails() =>
        Section("GlobalPaymentRails", "GLOBAL-PAYMENT-RAILS");

    /// <summary>Asset universality — fiat, digital assets, cross-bridges.</summary>
    [HttpGet("assets")]
    public IActionResult GetAssets() =>
        Section("AssetUniversality", "ASSET-UNIVERSALITY");

    /// <summary>Quantum fortress — declared encryption and infrastructure layers.</summary>
    [HttpGet("quantum-fortress")]
    public IActionResult GetQuantumFortress() =>
        Section("QuantumFortress", "QUANTUM-FORTRESS");

    /// <summary>Onboarding system — military ID, government tiers, private access.</summary>
    [HttpGet("onboarding")]
    public IActionResult GetOnboarding() =>
        Section("OnboardingSystem", "ONBOARDING-SYSTEM");

    /// <summary>
    /// Settlement authority matrix — bank legacy-system authority revocations
    /// and the genesis + universal-settlement finality declaration
    /// (config/settlement/settlement-authority.v1.yaml).
    /// </summary>
    [HttpGet("settlement-authority")]
    public IActionResult GetSettlementAuthority()
    {
        var node = _specs.GetSpec("settlement/settlement-authority.v1");
        if (node == null) return V8Envelope.SpecUnavailable("settlement/settlement-authority.v1");
        return Ok(V8Envelope.Ok(node, V8Envelope.SourceDeclared, "SETTLEMENT-AUTHORITY-OMEGAFINAL", Request));
    }

    private IActionResult Section(string name, string specId)
    {
        var node = _specs.GetSection(Spec, $"{Root}.{name}");
        if (node == null) return V8Envelope.SpecUnavailable(Spec);
        return Ok(V8Envelope.Ok(node, V8Envelope.SourceDeclared, specId, Request));
    }
}
