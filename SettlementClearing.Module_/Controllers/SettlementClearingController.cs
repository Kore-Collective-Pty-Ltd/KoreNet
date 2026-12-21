using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using SettlementClearing.Module.Services;

namespace SettlementClearing.Module.Controllers;

[ApiController]
[Route("api/v1/[controller]")]
[Authorize]
public class SettlementClearingController : ControllerBase
{
    private readonly ISettlementClearingService _service;
    private readonly ILogger<SettlementClearingController> _logger;

    public SettlementClearingController(ISettlementClearingService service, ILogger<SettlementClearingController> logger) { _service = service; _logger = logger; }

    [HttpPost("batches")]
    public async Task<IActionResult> CreateBatch([FromBody] CreateSettlementBatchRequest request, CancellationToken ct) => Ok(await _service.CreateSettlementBatchAsync(request, ct));

    [HttpPost("batches/{batchId}/entries")]
    public async Task<IActionResult> AddEntry(string batchId, [FromBody] SettlementEntry entry, CancellationToken ct) => Ok(await _service.AddToSettlementAsync(batchId, entry, ct));

    [HttpPost("batches/{batchId}/execute")]
    public async Task<IActionResult> ExecuteSettlement(string batchId, [FromQuery] string lickSignature, CancellationToken ct) => Ok(await _service.ExecuteSettlementAsync(batchId, lickSignature, ct));

    [HttpPost("clearing")]
    public async Task<IActionResult> SubmitForClearing([FromBody] ClearingRequest request, CancellationToken ct) => Ok(await _service.SubmitForClearingAsync(request, ct));

    [HttpGet("clearing/{clearingId}")]
    public async Task<IActionResult> GetClearingStatus(string clearingId, CancellationToken ct) => Ok(await _service.GetClearingStatusAsync(clearingId, ct));

    [HttpPost("netting")]
    public async Task<IActionResult> CalculateNetting([FromBody] NettingRequest request, CancellationToken ct) => Ok(await _service.CalculateNettingAsync(request, ct));

    [HttpGet("batches/{batchId}")]
    public async Task<IActionResult> GetSettlement(string batchId, CancellationToken ct) { var r = await _service.GetSettlementAsync(batchId, ct); return r == null ? NotFound() : Ok(r); }

    [HttpGet("batches")]
    public async Task<IActionResult> QuerySettlements([FromQuery] string? type, [FromQuery] string? status, [FromQuery] string? currency, [FromQuery] int limit = 100, CancellationToken ct = default) => Ok(await _service.QuerySettlementsAsync(new SettlementQuery(type, status, currency, limit), ct));

    [HttpPost("batches/{batchId}/reconcile")]
    public async Task<IActionResult> ReconcileSettlement(string batchId, [FromQuery] string lickSignature, CancellationToken ct) => Ok(await _service.ReconcileSettlementAsync(batchId, lickSignature, ct));

    [HttpPost("flash")]
    public async Task<IActionResult> FlashSettlement([FromBody] FlashSettlementRequest request, CancellationToken ct) => Ok(await _service.ExecuteFlashSettlementAsync(request, ct));

    [HttpGet("cycles/{cycleId}")]
    public async Task<IActionResult> GetSettlementCycle(string cycleId, CancellationToken ct) => Ok(await _service.GetSettlementCycleAsync(cycleId, ct));

    [HttpGet("health")]
    public async Task<IActionResult> Health() => Ok(new { healthy = await _service.GetHealthAsync(), module = "SettlementClearing", version = "7.7.7" });
}
