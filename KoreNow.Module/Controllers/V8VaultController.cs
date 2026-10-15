using Microsoft.AspNetCore.Mvc;
using KoreNow.Module.Services;

namespace KoreNow.Module.Controllers;

/// <summary>
/// v8 vault surface — sovereign vault asset allocations and master-key wallet
/// registry. Read-only declared data: quantities and valuations are stated
/// figures, NOT attested balances. No movement endpoints exist on this surface.
/// </summary>
[ApiController]
[Route("v8/vaults")]
public sealed class V8VaultController : ControllerBase
{
    private readonly IKoreNowSpecProvider _specs;

    public V8VaultController(IKoreNowSpecProvider specs) => _specs = specs;

    /// <summary>Sovereign vault asset allocation structure (8 vault nodes, declared).</summary>
    [HttpGet("allocations")]
    public IActionResult GetAllocations()
    {
        var data = _specs.GetSection("vaults/sovereign-vault-asset-allocation.v1", "allocations");
        if (data == null) return V8Envelope.SpecUnavailable("vaults/sovereign-vault-asset-allocation.v1");
        return Ok(V8Envelope.Ok(new
        {
            attestation = "declared — not attested balances",
            allocations = data
        }, V8Envelope.SourceDeclared, "SOVEREIGN-VAULT-ASSET-ALLOCATION-001", Request));
    }

    /// <summary>Sovereign vault master-key wallet registry (declared).</summary>
    [HttpGet("wallets")]
    public IActionResult GetWallets()
    {
        var data = _specs.GetSection("vaults/sovereign-vault-wallets.v1", "wallets");
        if (data == null) return V8Envelope.SpecUnavailable("vaults/sovereign-vault-wallets.v1");
        return Ok(V8Envelope.Ok(new
        {
            attestation = "declared — not attested balances",
            lockSpec = "DNA + Satellite Mesh Authentication (as declared)",
            wallets = data
        }, V8Envelope.SourceDeclared, "SOVEREIGN-VAULT-WALLETS-001", Request));
    }
}
