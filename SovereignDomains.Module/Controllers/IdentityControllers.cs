using Microsoft.AspNetCore.Mvc;
using SovereignDomains.Module.Services;

namespace SovereignDomains.Module.Controllers;

/// <summary>Tenant identity registry API.</summary>
[ApiController]
[Route("api/tenant-identity")]
public sealed class TenantIdentityController : ControllerBase
{
    private readonly TenantRegistryService _svc;
    public TenantIdentityController(TenantRegistryService svc) => _svc = svc;

    [HttpGet("tenants")]
    public async Task<IActionResult> List(CancellationToken ct) => Ok(await _svc.ListAsync(ct));

    [HttpGet("tenants/{code}")]
    public async Task<IActionResult> Get(string code, CancellationToken ct)
        => await _svc.GetAsync(code, ct) is { } t ? Ok(t) : NotFound();

    [HttpPost("tenants")]
    public async Task<IActionResult> Register([FromBody] RegisterTenantRequest req, CancellationToken ct)
        => Created($"/api/tenant-identity/tenants/{req.Code}",
            await _svc.RegisterAsync(req.Code, req.DisplayName, req.Region, req.EntraTenantId, ct));

    [HttpPost("tenants/{code}/status")]
    public async Task<IActionResult> SetStatus(string code, [FromBody] StatusRequest req, CancellationToken ct)
        => await _svc.SetStatusAsync(code, req.Status, ct) ? Ok() : NotFound();

    public sealed record RegisterTenantRequest(string Code, string DisplayName, string Region, string? EntraTenantId);
    public sealed record StatusRequest(string Status);
}

/// <summary>Fleet unification — single mesh view of services.</summary>
[ApiController]
[Route("api/unify")]
public sealed class UnifyController : ControllerBase
{
    private readonly FleetUnifyService _svc;
    public UnifyController(FleetUnifyService svc) => _svc = svc;

    [HttpGet("mesh")]
    public async Task<IActionResult> Mesh(CancellationToken ct) => Ok(await _svc.MeshAsync(ct));

    [HttpPost("services")]
    public async Task<IActionResult> Upsert([FromBody] UpsertServiceRequest req, CancellationToken ct)
    {
        await _svc.UpsertAsync(req.Service, req.Namespace, req.Domain, req.OwnerAgent, req.Posture, ct);
        return Accepted();
    }

    public sealed record UpsertServiceRequest(string Service, string Namespace, string Domain, string? OwnerAgent, string Posture);
}

/// <summary>KoreHQ — executive command summary.</summary>
[ApiController]
[Route("api/korehq")]
public sealed class KoreHqController : ControllerBase
{
    private readonly KoreHqService _svc;
    public KoreHqController(KoreHqService svc) => _svc = svc;

    [HttpGet("summary")]
    public async Task<IActionResult> Summary(CancellationToken ct) => Ok(await _svc.SummaryAsync(ct));

    [HttpPost("signals")]
    public async Task<IActionResult> Raise([FromBody] SignalRequest req, CancellationToken ct)
        => Ok(new { signalId = await _svc.RaiseSignalAsync(req.Kind, req.Severity, req.Title, req.DetailJson, ct) });

    public sealed record SignalRequest(string Kind, string Severity, string Title, string? DetailJson);
}

/// <summary>ISDO — instrument & settlement disclosure registry.</summary>
[ApiController]
[Route("api/isdo")]
public sealed class IsdoController : ControllerBase
{
    private readonly IsdoRegistryService _svc;
    public IsdoController(IsdoRegistryService svc) => _svc = svc;

    [HttpGet("instruments")]
    public async Task<IActionResult> List(CancellationToken ct) => Ok(await _svc.ListAsync(ct));

    [HttpPost("instruments")]
    public async Task<IActionResult> File([FromBody] FileInstrumentRequest req, CancellationToken ct)
        => Created("", new { instrumentId = await _svc.FileAsync(req.Isin, req.Kind, req.Issuer, req.Nominal, req.Currency, ct) });

    [HttpPost("instruments/{id:guid}/transition")]
    public async Task<IActionResult> Transition(Guid id, [FromBody] TransitionRequest req, CancellationToken ct)
        => await _svc.TransitionAsync(id, req.State, ct) ? Ok() : NotFound();

    public sealed record FileInstrumentRequest(string? Isin, string Kind, string Issuer, decimal Nominal, string Currency);
    public sealed record TransitionRequest(string State);
}
