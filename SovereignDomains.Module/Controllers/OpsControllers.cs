using Microsoft.AspNetCore.Mvc;
using SovereignDomains.Module.Services;

namespace SovereignDomains.Module.Controllers;

/// <summary>Reliability — SLI recording and SLO evaluation.</summary>
[ApiController]
[Route("api/reliability")]
public sealed class ReliabilityController : ControllerBase
{
    private readonly ReliabilityService _svc;
    public ReliabilityController(ReliabilityService svc) => _svc = svc;

    [HttpPost("measurements")]
    public async Task<IActionResult> Record([FromBody] MeasurementRequest req, CancellationToken ct)
    {
        await _svc.RecordAsync(req.Service, req.Ok, req.LatencyMs, ct);
        return Accepted();
    }

    [HttpGet("slo/{service}")]
    public async Task<IActionResult> Slo(string service, [FromQuery] int hours = 24, CancellationToken ct = default)
        => Ok(await _svc.SloAsync(service, hours, ct));

    public sealed record MeasurementRequest(string Service, bool Ok, int? LatencyMs);
}

/// <summary>Auto-heal — remediation telemetry log.</summary>
[ApiController]
[Route("api/autoheal")]
public sealed class AutoHealController : ControllerBase
{
    private readonly AutoHealService _svc;
    public AutoHealController(AutoHealService svc) => _svc = svc;

    [HttpPost("events")]
    public async Task<IActionResult> Record([FromBody] HealEventRequest req, CancellationToken ct)
        => Ok(new { eventId = await _svc.RecordAsync(req.Workload, req.Symptom, req.Action, req.Outcome, req.DetailJson, ct) });

    [HttpGet("events")]
    public async Task<IActionResult> Recent([FromQuery] int limit = 100, CancellationToken ct = default)
        => Ok(await _svc.RecentAsync(limit, ct));

    public sealed record HealEventRequest(string Workload, string Symptom, string Action, string Outcome, string? DetailJson);
}

/// <summary>Sentinel chat — operator threads on incidents.</summary>
[ApiController]
[Route("api/sentinel-chat")]
public sealed class SentinelChatController : ControllerBase
{
    private readonly SentinelChatService _svc;
    public SentinelChatController(SentinelChatService svc) => _svc = svc;

    [HttpPost("{incidentRef}/messages")]
    public async Task<IActionResult> Post(string incidentRef, [FromBody] MessageRequest req, CancellationToken ct)
        => Ok(new { messageId = await _svc.PostAsync(incidentRef, req.Author, req.Body, ct) });

    [HttpGet("{incidentRef}/messages")]
    public async Task<IActionResult> Thread(string incidentRef, CancellationToken ct)
        => Ok(await _svc.ThreadAsync(incidentRef, ct));

    public sealed record MessageRequest(string Author, string Body);
}

/// <summary>Shadow balancing — expected-vs-observed variance surface.</summary>
[ApiController]
[Route("api/shadow-balancing")]
public sealed class ShadowBalancingController : ControllerBase
{
    private readonly ShadowBalancingService _svc;
    public ShadowBalancingController(ShadowBalancingService svc) => _svc = svc;

    [HttpPost("observations")]
    public async Task<IActionResult> Observe([FromBody] ObserveRequest req, CancellationToken ct)
        => Ok(new { pairId = await _svc.ObserveAsync(req.AccountRef, req.Expected, req.Observed, req.Currency, ct) });

    [HttpGet("variance")]
    public async Task<IActionResult> Variance([FromQuery] decimal minAbs = 0.01m, CancellationToken ct = default)
        => Ok(await _svc.VarianceAsync(minAbs, ct));

    public sealed record ObserveRequest(string AccountRef, decimal Expected, decimal Observed, string Currency);
}

/// <summary>Reporting platform — definitions and generation-job ledger.</summary>
[ApiController]
[Route("api/reporting")]
public sealed class ReportingController : ControllerBase
{
    private readonly ReportingPlatformService _svc;
    public ReportingController(ReportingPlatformService svc) => _svc = svc;

    [HttpPut("definitions/{code}")]
    public async Task<IActionResult> Define(string code, [FromBody] DefineRequest req, CancellationToken ct)
    {
        await _svc.DefineAsync(code, req.Title, req.ScheduleCron, ct);
        return Ok();
    }

    [HttpPost("jobs/{code}")]
    public async Task<IActionResult> Enqueue(string code, CancellationToken ct)
        => Ok(new { jobId = await _svc.EnqueueAsync(code, ct) });

    [HttpPost("jobs/{jobId:long}/complete")]
    public async Task<IActionResult> Complete(long jobId, [FromBody] CompleteRequest req, CancellationToken ct)
        => await _svc.CompleteAsync(jobId, req.ContentSha256, ct) ? Ok() : Conflict("job not queued");

    [HttpGet("jobs")]
    public async Task<IActionResult> Jobs([FromQuery] string? code, CancellationToken ct)
        => Ok(await _svc.JobsAsync(code, ct));

    public sealed record DefineRequest(string Title, string? ScheduleCron);
    public sealed record CompleteRequest(string ContentSha256);
}

/// <summary>RememberMe — memorial/record registry.</summary>
[ApiController]
[Route("api/rememberme")]
public sealed class RememberMeController : ControllerBase
{
    private readonly RememberMeService _svc;
    public RememberMeController(RememberMeService svc) => _svc = svc;

    [HttpPost("records")]
    public async Task<IActionResult> Record([FromBody] RecordRequest req, CancellationToken ct)
        => Created("", new { recordId = await _svc.RecordAsync(req.Subject, req.Category, req.TributeJson, ct) });

    [HttpGet("records")]
    public async Task<IActionResult> Search([FromQuery] string? category, CancellationToken ct)
        => Ok(await _svc.SearchAsync(category, ct));

    public sealed record RecordRequest(string Subject, string Category, string? TributeJson);
}
