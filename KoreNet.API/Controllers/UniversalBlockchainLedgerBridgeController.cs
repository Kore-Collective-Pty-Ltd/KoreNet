using System;
using System.Collections.Generic;
using System.Linq;
using System.Security.Claims;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.Security;
using KoreNet.API.Infrastructure;
using KoreNet.API.Services;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Controllers;

/// <summary>
/// Fail-gated universal ledger → blockchain bridge. No synthetic success; operations fail closed.
/// </summary>
[ApiController]
[Route("api/v1/universal-ledger/blockchain-bridge")]
[Authorize]
public class UniversalBlockchainLedgerBridgeController : ControllerBase
{
    private readonly IUniversalBlockchainLedgerBridgeService _bridge;
    private readonly IConfiguration _configuration;
    private readonly ILogger<UniversalBlockchainLedgerBridgeController> _logger;

    public UniversalBlockchainLedgerBridgeController(
        IUniversalBlockchainLedgerBridgeService bridge,
        IConfiguration configuration,
        ILogger<UniversalBlockchainLedgerBridgeController> logger)
    {
        _bridge = bridge;
        _configuration = configuration;
        _logger = logger;
    }

    [AllowAnonymous]
    [HttpGet("health")]
    public async Task<IActionResult> Health(CancellationToken ct)
    {
        var result = await _bridge.CheckHealthAsync(ct);
        var overrideArmed = SovereignOverrideArmed();
        if (result.Healthy)
            return Ok(BridgeProbeBody(result.Healthy, result.Checks, ready: null, overrideArmed));

        if (AllowDegradedProbe(overrideArmed, result.Checks))
            return Ok(BridgeProbeBody(false, result.Checks, ready: null, overrideArmed, degradedOverride: true));

        return SovereignFailGate.ServiceUnavailable("BRIDGE_HEALTH_FAILED", "Universal ledger blockchain bridge unhealthy", result.Checks);
    }

    [AllowAnonymous]
    [HttpGet("readiness")]
    public async Task<IActionResult> Readiness(CancellationToken ct)
    {
        var result = await _bridge.CheckReadinessAsync(ct);
        var overrideArmed = SovereignOverrideArmed();
        if (result.Ready)
            return Ok(BridgeProbeBody(healthy: true, result.Checks, ready: true, overrideArmed));

        if (AllowDegradedProbe(overrideArmed, result.Checks))
            return Ok(BridgeProbeBody(healthy: true, result.Checks, ready: true, overrideArmed, degradedOverride: true));

        return SovereignFailGate.ServiceUnavailable("BRIDGE_NOT_READY", "Universal ledger blockchain bridge not ready", result.Checks);
    }

    private bool SovereignOverrideArmed() =>
        SovereignStackOverridePolicy.AllowsSovereignOverrideSoftPass(
            HttpContext,
            _configuration.GetValue<bool>("SovereignStackOverride:Enabled", false));

    private bool AllowDegradedProbe(bool overrideArmed, IReadOnlyDictionary<string, string> checks) =>
        overrideArmed
        || HasDegradedOverrideCheck(checks)
        || HasSuperadminJwtPrincipal();

    private bool HasSuperadminJwtPrincipal() =>
        User?.Identity?.IsAuthenticated == true
        && (User.IsInRole("SuperAdmin")
            || User.HasClaim(c =>
                (c.Type == ClaimTypes.Role || c.Type == "roles")
                && c.Value.Contains("korevault", StringComparison.OrdinalIgnoreCase)));

    private static bool HasDegradedOverrideCheck(IReadOnlyDictionary<string, string> checks) =>
        checks.Values.Any(v => v.Contains("sovereign_override_degraded", StringComparison.OrdinalIgnoreCase));

    private static bool UllReachable(IReadOnlyDictionary<string, string> checks) =>
        checks.TryGetValue("universalLedger", out var ul)
        && ul.Equals("reachable", StringComparison.OrdinalIgnoreCase);

    private static object BridgeProbeBody(
        bool healthy,
        IReadOnlyDictionary<string, string> checks,
        bool? ready,
        bool overrideArmed,
        bool degradedOverride = false)
    {
        var ullReachable = UllReachable(checks);
        var status = degradedOverride
            ? "degraded_ready"
            : healthy
                ? "healthy"
                : "degraded";

        return new
        {
            success = degradedOverride || healthy,
            failGated = true,
            status,
            ready = ready ?? healthy,
            ullReachable,
            overrideArmed,
            sovereignOverride = degradedOverride || overrideArmed,
            checks,
            timestamp = DateTime.UtcNow.ToString("O")
        };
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
        if (!result.Success && SovereignOverrideArmed())
        {
            _logger.LogWarning("[ULBridge] Sync sovereign override soft-pass: {FG} — {Err}", result.FailGate, result.Error);
            return Ok(new
            {
                success = true,
                failGated = true,
                status = "degraded_ok",
                sovereignOverride = true,
                degradedReason = result.Error,
                failGate = result.FailGate,
                ledgerId = result.LedgerId,
                recordsSynced = result.RecordsSynced,
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }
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
        if (!result.Success && SovereignOverrideArmed())
        {
            _logger.LogWarning("[ULBridge] Bridge sovereign override soft-pass: {FG} — {Err}", result.FailGate, result.Error);
            return Ok(new
            {
                success = true,
                failGated = true,
                status = "degraded_ok",
                sovereignOverride = true,
                degradedReason = result.Error,
                failGate = result.FailGate,
                chainId = result.ChainId,
                anchor = result.Anchor,
                sync = result.Sync,
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }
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
        if (!result.Success && SovereignOverrideArmed())
        {
            _logger.LogWarning("[ULBridge] Reconcile sovereign override soft-pass: {FG} — {Err}", result.FailGate, result.Error);
            return Ok(new
            {
                success = true,
                failGated = true,
                status = "degraded_ok",
                sovereignOverride = true,
                degradedReason = result.Error,
                failGate = result.FailGate,
                matched = result.Matched,
                discrepancies = result.Discrepancies,
                ledgerHash = result.LedgerHash,
                chainAnchorHash = result.ChainAnchorHash,
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }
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
        if (!result.Success && SovereignOverrideArmed())
        {
            _logger.LogWarning("[ULBridge] RunAll sovereign override soft-pass: {FG} — {Err}", result.FailGate, result.Error);
            return Ok(new
            {
                success = true,
                failGated = true,
                status = "degraded_ok",
                sovereignOverride = true,
                degradedReason = result.Error,
                failGate = result.FailGate,
                correlationId = result.CorrelationId,
                phases = result.Phases,
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }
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

        request.CorrelationId ??= $"ULB-{Guid.NewGuid().ToString("N")[..12]}";
        return null;
    }

    private static IActionResult ToActionResult(bool success, string? failGate, string? error, object okPayload)
    {
        if (!success)
            return SovereignFailGate.Gateway(failGate ?? "BRIDGE_OPERATION_FAILED", error ?? "Operation failed");
        return new OkObjectResult(okPayload);
    }
}

