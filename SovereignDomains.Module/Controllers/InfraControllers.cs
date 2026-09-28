using System.Text.Json;
using Microsoft.AspNetCore.Mvc;
using SovereignDomains.Module.Services;

namespace SovereignDomains.Module.Controllers;

/// <summary>KorePayX — payment instruction intake ledger (never executes money movement).</summary>
[ApiController]
[Route("api/korepayx")]
public sealed class KorePayXController : ControllerBase
{
    private readonly KorePayXService _svc;
    public KorePayXController(KorePayXService svc) => _svc = svc;

    [HttpPost("instructions")]
    public async Task<IActionResult> Receive([FromBody] InstructionRequest req, CancellationToken ct)
        => Created("", new { instructionId = await _svc.ReceiveAsync(req.DebtorRef, req.CreditorRef, req.Amount, req.Currency, req.EndToEndId, ct) });

    [HttpGet("instructions/{id:guid}")]
    public async Task<IActionResult> Status(Guid id, CancellationToken ct)
        => await _svc.StatusAsync(id, ct) is { } s ? Ok(s) : NotFound();

    [HttpPost("instructions/{id:guid}/transition")]
    public async Task<IActionResult> Transition(Guid id, [FromBody] TransitionRequest req, CancellationToken ct)
        => await _svc.TransitionAsync(id, req.Status, ct) ? Ok() : NotFound();

    public sealed record InstructionRequest(string DebtorRef, string CreditorRef, decimal Amount, string Currency, string EndToEndId);
    public sealed record TransitionRequest(string Status);
}

/// <summary>Sahara corridor — route registry.</summary>
[ApiController]
[Route("api/sahara")]
public sealed class SaharaController : ControllerBase
{
    private readonly SaharaCorridorService _svc;
    public SaharaController(SaharaCorridorService svc) => _svc = svc;

    [HttpPost("routes")]
    public async Task<IActionResult> Open([FromBody] RouteRequest req, CancellationToken ct)
        => Created("", new { routeId = await _svc.OpenAsync(req.Corridor, req.Origin, req.Destination, req.Rails, ct) });

    [HttpGet("routes")]
    public async Task<IActionResult> List([FromQuery] string? corridor, CancellationToken ct)
        => Ok(await _svc.ListAsync(corridor, ct));

    public sealed record RouteRequest(string Corridor, string Origin, string Destination, string[] Rails);
}

/// <summary>SmartCity — telemetry ingest and latest-value queries.</summary>
[ApiController]
[Route("api/smartcity")]
public sealed class SmartCityController : ControllerBase
{
    private readonly SmartCityService _svc;
    public SmartCityController(SmartCityService svc) => _svc = svc;

    [HttpPost("telemetry")]
    public async Task<IActionResult> Ingest([FromBody] TelemetryRequest req, CancellationToken ct)
    {
        await _svc.IngestAsync(req.Site, req.Metric, req.Value, ct);
        return Accepted();
    }

    [HttpGet("sites/{site}/latest")]
    public async Task<IActionResult> Latest(string site, CancellationToken ct)
        => Ok(await _svc.LatestAsync(site, ct));

    public sealed record TelemetryRequest(string Site, string Metric, decimal Value);
}

/// <summary>Spot commodity exchange — order book.</summary>
[ApiController]
[Route("api/spot-commodity-exchange")]
public sealed class SpotCommodityController : ControllerBase
{
    private readonly SpotCommodityService _svc;
    public SpotCommodityController(SpotCommodityService svc) => _svc = svc;

    [HttpPost("orders")]
    public async Task<IActionResult> Place([FromBody] OrderRequest req, CancellationToken ct)
        => Created("", new { orderId = await _svc.PlaceAsync(req.Commodity, req.Side, req.Quantity, req.Price, req.Currency, ct) });

    [HttpGet("book/{commodity}")]
    public async Task<IActionResult> Book(string commodity, CancellationToken ct)
        => Ok(await _svc.BookAsync(commodity, ct));

    [HttpPost("orders/{id:guid}/cancel")]
    public async Task<IActionResult> Cancel(Guid id, CancellationToken ct)
        => await _svc.CancelAsync(id, ct) ? Ok() : NotFound();

    public sealed record OrderRequest(string Commodity, string Side, decimal Quantity, decimal Price, string Currency);
}

/// <summary>Ethereum node — real JSON-RPC relay + sync status.</summary>
[ApiController]
[Route("api/ethereum-node")]
public sealed class EthereumNodeController : ControllerBase
{
    private readonly EthereumNodeService _svc;
    public EthereumNodeController(EthereumNodeService svc) => _svc = svc;

    [HttpGet("status")]
    public async Task<IActionResult> Status(CancellationToken ct)
    {
        try { return Ok(await _svc.StatusAsync(ct)); }
        catch (InvalidOperationException) { return StatusCode(503, new { error = "ethereum-rpc-not-configured" }); }
    }

    [HttpPost("rpc")]
    public async Task<IActionResult> Rpc([FromBody] RpcRequest req, CancellationToken ct)
    {
        try { return Ok(await _svc.RelayAsync(req.Method, req.Params ?? Array.Empty<object>(), ct)); }
        catch (InvalidOperationException) { return StatusCode(503, new { error = "ethereum-rpc-not-configured" }); }
    }

    public sealed record RpcRequest(string Method, object?[]? Params);
}

/// <summary>NI 43-101 technical report registry.</summary>
[ApiController]
[Route("api/form-43-101")]
public sealed class Form43101Controller : ControllerBase
{
    private readonly Form43101Service _svc;
    public Form43101Controller(Form43101Service svc) => _svc = svc;

    [HttpPost("reports")]
    public async Task<IActionResult> File([FromBody] FileReportRequest req, CancellationToken ct)
        => Created("", new { reportId = await _svc.FileAsync(req.Project, req.Revision, req.QualifiedPerson, req.EffectiveDate, req.FileSha256, ct) });

    [HttpGet("reports")]
    public async Task<IActionResult> List([FromQuery] string? project, CancellationToken ct)
        => Ok(await _svc.ListAsync(project, ct));

    public sealed record FileReportRequest(string Project, int Revision, string QualifiedPerson, DateOnly EffectiveDate, string FileSha256);
}

/// <summary>DigitalBridge — corridor bridge registry.</summary>
[ApiController]
[Route("api/digitalbridge")]
public sealed class DigitalBridgeController : ControllerBase
{
    private readonly DigitalBridgeService _svc;
    public DigitalBridgeController(DigitalBridgeService svc) => _svc = svc;

    [HttpPost("bridges")]
    public async Task<IActionResult> Register([FromBody] BridgeRequest req, CancellationToken ct)
        => Created("", new { bridgeId = await _svc.RegisterAsync(req.Corridor, req.SourceRail, req.TargetRail, req.Direction, ct) });

    [HttpGet("bridges")]
    public async Task<IActionResult> List(CancellationToken ct) => Ok(await _svc.ListAsync(ct));

    [HttpPost("bridges/{id:guid}/live")]
    public async Task<IActionResult> SetLive(Guid id, [FromBody] LiveRequest req, CancellationToken ct)
        => await _svc.SetLiveAsync(id, req.Live, ct) ? Ok() : NotFound();

    public sealed record BridgeRequest(string Corridor, string SourceRail, string TargetRail, string Direction);
    public sealed record LiveRequest(bool Live);
}

/// <summary>Grafana dashboard provisioning store.</summary>
[ApiController]
[Route("api/grafana-dashboard")]
public sealed class GrafanaDashboardController : ControllerBase
{
    private readonly GrafanaDashboardService _svc;
    public GrafanaDashboardController(GrafanaDashboardService svc) => _svc = svc;

    [HttpPut("dashboards/{uid}")]
    public async Task<IActionResult> Publish(string uid, [FromBody] PublishRequest req, CancellationToken ct)
        => Ok(new { revision = await _svc.PublishAsync(uid, req.Title, req.Folder, req.Body, ct) });

    [HttpGet("dashboards")]
    public async Task<IActionResult> List(CancellationToken ct) => Ok(await _svc.ListAsync(ct));

    [HttpGet("dashboards/{uid}")]
    public async Task<IActionResult> Get(string uid, CancellationToken ct)
        => await _svc.GetAsync(uid, ct) is { } b ? Content(b.GetRawText(), "application/json") : NotFound();

    public sealed record PublishRequest(string Title, string Folder, JsonElement Body);
}
