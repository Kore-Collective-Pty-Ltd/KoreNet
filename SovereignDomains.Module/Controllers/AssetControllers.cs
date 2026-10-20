using System.Text.Json;
using Microsoft.AspNetCore.Mvc;
using SovereignDomains.Module.Services;

namespace SovereignDomains.Module.Controllers;

/// <summary>Token/asset registries — one real controller per asset class.</summary>
public abstract class AssetRegistryControllerBase : ControllerBase
{
    protected abstract string AssetClass { get; }
    private TokenRegistryService Svc => HttpContext.RequestServices.GetRequiredService<TokenRegistryService>();

    [HttpGet]
    public async Task<IActionResult> List(CancellationToken ct) => Ok(await Svc.ListAsync(AssetClass, ct));

    [HttpPost("issue")]
    public async Task<IActionResult> Issue([FromBody] IssueRequest req, CancellationToken ct)
        => Created("", new { assetId = await Svc.IssueAsync(AssetClass, req.Symbol, req.Issuer, req.Quantity, req.Unit, req.Payload, ct) });

    [HttpGet("verify/{assetId:guid}")]
    public async Task<IActionResult> Verify(Guid assetId, CancellationToken ct)
        => await Svc.VerifyAsync(assetId, ct) is { } r ? Ok(r) : NotFound();

    public sealed record IssueRequest(string Symbol, string Issuer, decimal Quantity, string Unit, object? Payload);
}

[ApiController][Route("api/green-bonds")] public sealed class GreenBondsController : AssetRegistryControllerBase { protected override string AssetClass => "green_bond"; }
[ApiController][Route("api/energy-credits")] public sealed class EnergyCreditsController : AssetRegistryControllerBase { protected override string AssetClass => "energy_credit"; }
[ApiController][Route("api/carbon-credits")] public sealed class CarbonCreditsController : AssetRegistryControllerBase { protected override string AssetClass => "carbon_credit"; }
[ApiController][Route("api/community-projects-tax")] public sealed class CommunityProjectsTaxController : AssetRegistryControllerBase { protected override string AssetClass => "community_projects_tax"; }
[ApiController][Route("api/fux-token")] public sealed class FuxTokenController : AssetRegistryControllerBase { protected override string AssetClass => "fux_token"; }
[ApiController][Route("api/gfv-tokens")] public sealed class GfvTokensController : AssetRegistryControllerBase { protected override string AssetClass => "gfv_token"; }

/// <summary>Diamond certification registry + chained verification.</summary>
[ApiController]
[Route("api/diamond-certification")]
public sealed class DiamondCertController : ControllerBase
{
    private readonly DiamondCertService _svc;
    public DiamondCertController(DiamondCertService svc) => _svc = svc;

    [HttpPost("certificates")]
    public async Task<IActionResult> Issue([FromBody] CertRequest req, CancellationToken ct)
        => Created("", new { certId = await _svc.IssueAsync(req.StoneRef, req.Carat, req.Colour, req.Clarity, req.Cut, req.Origin, ct) });

    [HttpPost("certificates/{stoneRef}/verify")]
    public async Task<IActionResult> Verify(string stoneRef, [FromBody] VerifyRequest req, CancellationToken ct)
        => await _svc.VerifyAsync(stoneRef, req.Verifier, ct) is { } vid ? Ok(new { verificationId = vid }) : NotFound();

    [HttpGet("certificates")]
    public async Task<IActionResult> List(CancellationToken ct) => Ok(await _svc.ListAsync(ct));

    public sealed record CertRequest(string StoneRef, decimal Carat, string Colour, string Clarity, string Cut, string? Origin);
    public sealed record VerifyRequest(string Verifier);
}

/// <summary>Physical storage network — node registry and attestation.</summary>
[ApiController]
[Route("api/physical-storage-network")]
public sealed class PhysicalStorageController : ControllerBase
{
    private readonly PhysicalStorageService _svc;
    public PhysicalStorageController(PhysicalStorageService svc) => _svc = svc;

    [HttpPost("nodes")]
    public async Task<IActionResult> Register([FromBody] NodeRequest req, CancellationToken ct)
        => Created("", new { nodeId = await _svc.RegisterAsync(req.SiteCode, req.Kind, req.CapacityUnits, ct) });

    [HttpPost("nodes/{nodeId:guid}/attest")]
    public async Task<IActionResult> Attest(Guid nodeId, [FromBody] AttestRequest req, CancellationToken ct)
        => await _svc.AttestAsync(nodeId, req.UsedUnits, ct) ? Ok() : Conflict("unknown node or over-capacity");

    [HttpGet("capacity")]
    public async Task<IActionResult> Capacity(CancellationToken ct) => Ok(await _svc.CapacityAsync(ct));

    public sealed record NodeRequest(string SiteCode, string Kind, decimal CapacityUnits);
    public sealed record AttestRequest(decimal UsedUnits);
}

/// <summary>IoT/RFID tag tracking.</summary>
[ApiController]
[Route("api/iot-rfid-tracking")]
public sealed class IotRfidController : ControllerBase
{
    private readonly IotRfidService _svc;
    public IotRfidController(IotRfidService svc) => _svc = svc;

    [HttpPut("tags/{tagId}")]
    public async Task<IActionResult> Register(string tagId, [FromBody] TagRequest req, CancellationToken ct)
    {
        await _svc.RegisterTagAsync(tagId, req.AssetRef, ct);
        return Ok();
    }

    [HttpPost("reads")]
    public async Task<IActionResult> Read([FromBody] ReadRequest req, CancellationToken ct)
        => Ok(new { readId = await _svc.ReadAsync(req.TagId, req.ReaderSite, req.Rssi, ct) });

    [HttpGet("tags/{tagId}")]
    public async Task<IActionResult> Track(string tagId, CancellationToken ct)
        => await _svc.TrackAsync(tagId, ct) is { } t ? Ok(t) : NotFound();

    public sealed record TagRequest(string AssetRef);
    public sealed record ReadRequest(string TagId, string ReaderSite, int? Rssi);
}
