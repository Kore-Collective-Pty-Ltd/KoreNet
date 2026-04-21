using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using NostroManagement.Module.Services;

namespace NostroManagement.Module.Controllers;

[ApiController]
[Route("api/v1/[controller]")]
[Authorize]
public class NostroManagementController : ControllerBase
{
    private readonly INostroManagementService _service;
    private readonly ILogger<NostroManagementController> _logger;

    public NostroManagementController(INostroManagementService service, ILogger<NostroManagementController> logger) { _service = service; _logger = logger; }

    [HttpPost]
    public async Task<IActionResult> RegisterNostroAccount([FromBody] RegisterNostroRequest request, CancellationToken ct) => Ok(await _service.RegisterNostroAccountAsync(request, ct));

    [HttpPut("{nostroId}")]
    public async Task<IActionResult> UpdateNostroAccount(string nostroId, [FromBody] UpdateNostroRequest request, CancellationToken ct) => Ok(await _service.UpdateNostroAccountAsync(nostroId, request, ct));

    [HttpGet("{nostroId}")]
    public async Task<IActionResult> GetNostroAccount(string nostroId, CancellationToken ct) { var r = await _service.GetNostroAccountAsync(nostroId, ct); return r == null ? NotFound() : Ok(r); }

    [HttpGet]
    public async Task<IActionResult> QueryNostroAccounts([FromQuery] string? bankId, [FromQuery] string? currency, [FromQuery] string? status, [FromQuery] int limit = 100, CancellationToken ct = default) => Ok(await _service.QueryNostroAccountsAsync(new NostroQuery(bankId, currency, status, limit), ct));

    [HttpGet("{nostroId}/position")]
    public async Task<IActionResult> GetPosition(string nostroId, CancellationToken ct) => Ok(await _service.GetPositionAsync(nostroId, ct));

    [HttpGet("positions/{bankId}")]
    public async Task<IActionResult> GetAllPositions(string bankId, CancellationToken ct) => Ok(await _service.GetAllPositionsAsync(bankId, ct));

    [HttpPost("{nostroId}/reconcile")]
    public async Task<IActionResult> ReconcileNostro(string nostroId, [FromQuery] string lickSignature, CancellationToken ct) => Ok(await _service.ReconcileNostroAsync(nostroId, lickSignature, ct));

    [HttpPost("bulk-reconcile/{bankId}")]
    public async Task<IActionResult> BulkReconcile(string bankId, [FromQuery] string lickSignature, CancellationToken ct) => Ok(await _service.BulkReconcileAsync(bankId, lickSignature, ct));

    [HttpPost("optimize-liquidity/{bankId}")]
    public async Task<IActionResult> OptimizeLiquidity(string bankId, [FromQuery] string lickSignature, CancellationToken ct) => Ok(await _service.OptimizeLiquidityAsync(bankId, lickSignature, ct));

    [HttpGet("{nostroId}/statement")]
    public async Task<IActionResult> GetNostroStatement(string nostroId, [FromQuery] DateTime? fromDate, [FromQuery] DateTime? toDate, [FromQuery] int limit = 100, CancellationToken ct = default) => Ok(await _service.GetNostroStatementAsync(nostroId, new StatementQuery(fromDate, toDate, limit), ct));

    [HttpPost("{nostroId}/mt950")]
    public async Task<IActionResult> SendMT950(string nostroId, [FromQuery] string lickSignature, CancellationToken ct) => Ok(await _service.SendMT950Async(nostroId, lickSignature, ct));

    [HttpGet("health")]
    public async Task<IActionResult> Health() => Ok(new { healthy = await _service.GetHealthAsync(), module = "NostroManagement", version = "7.7.7" });
}
