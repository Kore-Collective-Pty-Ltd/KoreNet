using System;
using System.Threading;
using System.Threading.Tasks;
using KoreNet.API.Infrastructure;
using KoreNet.API.Services;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Controllers;

/// <summary>
/// Fail-gated universal ledger ? blockchain bridge. No synthetic success; operations fail closed.
/// </summary>
[ApiController]
[Route("api/v1/universal-ledger/blockchain-bridge")]
[AllowAnonymous]
public class UniversalBlockchainLedgerBridgeController : ControllerBase
{
    private readonly IUniversalBlockchainLedgerBridgeService _bridge;
    private readonly ILogger<UniversalBlockchainLedgerBridgeController> _logger;

    public UniversalBlockchainLedgerBridgeController(
        IUniversalBlockchainLedgerBridgeService bridge,
        ILogger<UniversalBlockchainLedgerBridgeController> logger)
    {
        _bridge = bridge;
        _logger = logger;
    }

    [HttpGet("health")]
    public async Task<IActionResult> Health(CancellationToken ct)
    {
        var result = await _bridge.CheckHealthAsync(ct);
        if (!result.Healthy)
            return SovereignFailGate.ServiceUnavailable("BRIDGE_HEALTH_FAILED", "Universal ledger blockchain bridge unhealthy", result.Checks);
        return Ok(new { success = true, failGated = true, checks = result.Checks, timestamp = DateTime.UtcNow.ToString("O") });
    }

    [HttpGet("readiness")]
    public async Task<IActionResult> Readiness(CancellationToken ct)
    {
        var result = await _bridge.CheckReadinessAsync(ct);
        if (!result.Ready)
            return SovereignFailGate.ServiceUnavailable("BRIDGE_NOT_READY", "Universal ledger blockchain bridge not ready", result.Checks);
        return Ok(new { success = true, failGated = true, checks = result.Checks, timestamp = DateTime.UtcNow.ToString("O") });
    }

    [HttpPost("seed-shadow")]
    public async Task<IActionResult> SeedShadow([FromBody] UniversalLedgerBridgeRequest request, CancellationToken ct)
    {
        var validation = ValidateRequest(request);
        if (validation != null) return validation;

        var result = await _bridge.SeedShadowLedgerAsync(request, ct);
        return ToActionResult(result.Success, result.FailGate, result.Error, new
        {
            success = true,
            failGated = true,
            result.Created,
            result.EntryId,
            result.KoreId,
            timestamp = DateTime.UtcNow.ToString("O")
        });
    }

    [HttpPost("anchor")]
    public async Task<IActionResult> Anchor([FromBody] UniversalLedgerBridgeRequest request, CancellationToken ct)
    {
        var validation = ValidateRequest(request);
        if (validation != null) return validation;

        var result = await _bridge.AnchorLedgerAsync(request, ct);
        return ToActionResult(result.Success, result.FailGate, result.Error, new
        {
            success = true,
            failGated = true,
            result.AnchorHash,
            result.TxId,
            result.Network,
            result.EntryId,
            result.KoreId,
            timestamp = DateTime.UtcNow.ToString("O")
        });
    }

    [HttpPost("sync")]
    public async Task<IActionResult> Sync([FromBody] UniversalLedgerBridgeRequest request, CancellationToken ct)
    {
        var validation = ValidateRequest(request);
        if (validation != null) return validation;

        var result = await _bridge.SyncLedgerToBlockchainAsync(request, ct);
        return ToActionResult(result.Success, result.FailGate, result.Error, new
        {
            success = true,
            failGated = true,
            result.LedgerId,
            result.RecordsSynced,
            timestamp = DateTime.UtcNow.ToString("O")
        });
    }

    [HttpPost("bridge")]
    public async Task<IActionResult> Bridge([FromBody] UniversalLedgerBridgeRequest request, CancellationToken ct)
    {
        var validation = ValidateRequest(request);
        if (validation != null) return validation;

        var result = await _bridge.BridgeLedgerToBlockchainAsync(request, ct);
        return ToActionResult(result.Success, result.FailGate, result.Error, new
        {
            success = true,
            failGated = true,
            result.ChainId,
            anchor = result.Anchor,
            sync = result.Sync,
            timestamp = DateTime.UtcNow.ToString("O")
        });
    }

    [HttpPost("reconcile")]
    public async Task<IActionResult> Reconcile([FromBody] UniversalLedgerBridgeRequest request, CancellationToken ct)
    {
        var validation = ValidateRequest(request);
        if (validation != null) return validation;

        var result = await _bridge.ReconcileAsync(request, ct);
        return ToActionResult(result.Success, result.FailGate, result.Error, new
        {
            success = true,
            failGated = true,
            result.Matched,
            result.Discrepancies,
            result.LedgerHash,
            result.ChainAnchorHash,
            timestamp = DateTime.UtcNow.ToString("O")
        });
    }

    [HttpPost("broadcast")]
    public async Task<IActionResult> Broadcast([FromBody] UniversalLedgerBridgeRequest request, CancellationToken ct)
    {
        var validation = ValidateRequest(request);
        if (validation != null) return validation;

        var result = await _bridge.BroadcastAsync(request, ct);
        return ToActionResult(result.Success, result.FailGate, result.Error, new
        {
            success = true,
            failGated = true,
            result.TargetsBroadcast,
            result.ServiceBusTopic,
            timestamp = DateTime.UtcNow.ToString("O")
        });
    }

    [HttpPost("run-all")]
    public async Task<IActionResult> RunAll([FromBody] UniversalLedgerBridgeRequest request, CancellationToken ct)
    {
        var validation = ValidateRequest(request);
        if (validation != null) return validation;

        var result = await _bridge.RunAllAsync(request, ct);
        return ToActionResult(result.Success, result.FailGate, result.Error, new
        {
            success = true,
            failGated = true,
            result.CorrelationId,
            result.Phases,
            status = "RUN_ALL_COMPLETE",
            timestamp = DateTime.UtcNow.ToString("O")
        });
    }

    private IActionResult? ValidateRequest(UniversalLedgerBridgeRequest request)
    {
        if (request == null)
            return SovereignFailGate.BadRequest("MISSING_REQUEST", "Request body is required");

        var hasKey = !string.IsNullOrWhiteSpace(request.EntryId)
                       || !string.IsNullOrWhiteSpace(request.KoreId)
                       || !string.IsNullOrWhiteSpace(request.Uetr)
                       || request.SettlementTransactionId.HasValue
                       || !string.IsNullOrWhiteSpace(request.PaymentId);

        if (!hasKey)
            return SovereignFailGate.BadRequest(
                "MISSING_LEDGER_KEY",
                "Provide EntryId, KoreId, Uetr, SettlementTransactionId, or PaymentId");

        request.CorrelationId ??= $"ULB-{Guid.NewGuid():N[..12]}";
        return null;
    }

    private static IActionResult ToActionResult(bool success, string? failGate, string? error, object okPayload)
    {
        if (!success)
            return SovereignFailGate.Gateway(failGate ?? "BRIDGE_OPERATION_FAILED", error ?? "Operation failed");
        return new OkObjectResult(okPayload);
    }
}
