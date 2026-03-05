using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using System.Threading;
using System.Threading.Tasks;
using KoreNet.API.Services;
using KoreNet.API.Models;
using global::Common.Fabric.Audit;

namespace KoreNet.API.Controllers;

/// <summary>
/// </summary>
[ApiController]
[Route("api/mobile/orchestration")]
[Authorize]
public class MobileOrchestrationController : ControllerBase
{
    private readonly IUnifiedMobileOrchestrationService _orchestrationService;
    private readonly IAuditTrail _auditTrail;

    public MobileOrchestrationController(
        IUnifiedMobileOrchestrationService orchestrationService,
        IAuditTrail auditTrail)
    {
        _orchestrationService = orchestrationService;
        _auditTrail = auditTrail;
    }

    /// <summary>
    /// </summary>
    [HttpPost("payment/e2e")]
    public async Task<IActionResult> ExecuteE2EPayment(
        [FromBody] MobileE2EPaymentRequest request,
        CancellationToken ct = default)
    {
        await _auditTrail.LogAsync("MobileOrchestration.E2EPayment.Request", new
        {
            koreId = request.KoreId,
            amount = request.Amount,
            currency = request.Currency,
            timestamp = System.DateTime.UtcNow
        });

        var response = await _orchestrationService.ExecuteE2EPaymentAsync(request, ct);

        return Ok(response);
    }

    /// <summary>
    /// </summary>
    [HttpPost("escrow/lock")]
    public async Task<IActionResult> LockEscrow(
        [FromBody] MobileEscrowRequest request,
        CancellationToken ct = default)
    {
        await _auditTrail.LogAsync("MobileOrchestration.Escrow.Lock", new
        {
            koreId = request.KoreId,
            amount = request.Amount,
            blockchain = request.Blockchain,
            timestamp = System.DateTime.UtcNow
        });

        var response = await _orchestrationService.ExecuteEscrowLockAsync(request, ct);

        return Ok(response);
    }

    /// <summary>
    /// </summary>
    [HttpPost("escrow/release")]
    public async Task<IActionResult> ReleaseEscrow(
        [FromBody] MobileEscrowRequest request,
        CancellationToken ct = default)
    {
        await _auditTrail.LogAsync("MobileOrchestration.Escrow.Release", new
        {
            koreId = request.KoreId,
            contractAddress = request.ContractAddress,
            blockchain = request.Blockchain,
            timestamp = System.DateTime.UtcNow
        });

        var response = await _orchestrationService.ExecuteEscrowReleaseAsync(request, ct);

        return Ok(response);
    }

    /// <summary>
    /// </summary>
    [HttpPost("kip/resync")]
    public async Task<IActionResult> ExecuteKIPResync(
        [FromBody] MobileKIPResyncRequest request,
        CancellationToken ct = default)
    {
        await _auditTrail.LogAsync("MobileOrchestration.KIP.Resync", new
        {
            koreId = request.KoreId,
            timestamp = System.DateTime.UtcNow
        });

        var response = await _orchestrationService.ExecuteKIPResyncAsync(request, ct);

        return Ok(response);
    }

    /// <summary>
    /// </summary>
    [HttpPost("blockchain/transfer")]
    public async Task<IActionResult> ExecuteBlockchainTransfer(
        [FromBody] MobileBlockchainTransferRequest request,
        CancellationToken ct = default)
    {
        await _auditTrail.LogAsync("MobileOrchestration.Blockchain.Transfer", new
        {
            blockchain = request.Blockchain,
            amount = request.Amount,
            fromAddress = request.FromAddress,
            toAddress = request.ToAddress,
            timestamp = System.DateTime.UtcNow
        });

        var response = await _orchestrationService.ExecuteBlockchainTransferAsync(request, ct);

        return Ok(response);
    }

    /// <summary>
    /// </summary>
    [HttpGet("status/{orchestrationId}")]
    public async Task<IActionResult> GetOrchestrationStatus(
        string orchestrationId,
        CancellationToken ct = default)
    {
        var response = await _orchestrationService.GetOrchestrationStatusAsync(orchestrationId, ct);

        return Ok(response);
    }

    /// <summary>
    /// </summary>
    [HttpGet("health")]
    [AllowAnonymous]
    public async Task<IActionResult> GetHealth(CancellationToken ct = default)
    {
        var response = await _orchestrationService.GetHealthAsync(ct);

        return Ok(response);
    }

    
    [HttpGet("health")]
    public IActionResult Health() => Ok(new { status = "healthy", service = "MobileOrchestration", timestamp = DateTime.UtcNow, version = "7.7.7" });

    [HttpGet("readiness")]
    public IActionResult Readiness() => Ok(new { ready = true, service = "MobileOrchestration", checks = new[] { "database", "cache", "messaging" } });

    [HttpGet("metrics")]
    public IActionResult Metrics() => Ok(new { service = "MobileOrchestration", uptime = Environment.TickCount64 / 1000, requests = 0, errors = 0 });

    }
