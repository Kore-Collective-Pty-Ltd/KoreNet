using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Mvc;
using Sentinel.Core.Services.OmniView;

namespace Sentinel.API.Controllers;

[ApiController]
[Route("api/omniview")]
public class OmniViewController : ControllerBase
{
    private readonly IUniversalOmniViewService _omniView;
    private readonly IGlobalAuditService _globalAudit;

    public OmniViewController(IUniversalOmniViewService omniView, IGlobalAuditService globalAudit)
    {
        _omniView = omniView;
        _globalAudit = globalAudit;
    }

    [HttpGet("snapshot")]
    public async Task<IActionResult> GetSnapshot([FromQuery] string scope = "UNIVERSAL", CancellationToken ct = default)
    {
        var result = await _omniView.GetUniversalSnapshotAsync(scope, ct);
        return Ok(result);
    }

    [HttpGet("fleet-status")]
    public async Task<IActionResult> GetFleetStatus(CancellationToken ct = default)
    {
        var result = await _omniView.GetFleetStatusMatrixAsync(ct);
        return Ok(result);
    }

    [HttpPost("scan")]
    public async Task<IActionResult> RunParallelScan([FromBody] ParallelScanConfig config, CancellationToken ct = default)
    {
        var result = await _omniView.RunParallelScanAsync(config, ct);
        return Ok(result);
    }

    [HttpGet("audit-universe")]
    public async Task<IActionResult> GetAuditUniverse([FromQuery] string classification = "OMEGA", CancellationToken ct = default)
    {
        var result = await _omniView.QueryAuditUniverseAsync(classification, ct);
        return Ok(result);
    }

    [HttpGet("cross-system-trace/{entityId}")]
    public async Task<IActionResult> CrossSystemTrace(string entityId, CancellationToken ct = default)
    {
        var result = await _omniView.CrossSystemTraceAsync(entityId, ct);
        return Ok(result);
    }

    [HttpGet("alerts")]
    public async Task<IActionResult> GetAlerts(CancellationToken ct = default)
    {
        var result = await _omniView.GetRealTimeAlertMatrixAsync(ct);
        return Ok(result);
    }

    [HttpGet("sovereign-intel/{entityId}")]
    public async Task<IActionResult> GetSovereignIntel(string entityId, CancellationToken ct = default)
    {
        var result = await _omniView.GetSovereignIntelFeedAsync(entityId, ct);
        return Ok(result);
    }

    [HttpPost("symbolic-audit")]
    public async Task<IActionResult> RunSymbolicAudit([FromBody] SymbolicAuditRequest req, CancellationToken ct = default)
    {
        var result = await _omniView.RunSymbolicAuditAsync(req.EntityId, req.AuditScope, ct);
        return Ok(result);
    }

    [HttpGet("compliance-universe")]
    public async Task<IActionResult> GetComplianceUniverse(CancellationToken ct = default)
    {
        var result = await _omniView.GetComplianceUniverseSnapshotAsync(ct);
        return Ok(result);
    }

    [HttpGet("entity-graph/{entityId}")]
    public async Task<IActionResult> GetEntityGraph(string entityId, CancellationToken ct = default)
    {
        var result = await _omniView.GetEntityGraphAsync(entityId, ct);
        return Ok(result);
    }

    [HttpGet("omega-health")]
    public async Task<IActionResult> GetOmegaHealth(CancellationToken ct = default)
    {
        var result = await _omniView.GetOmegaHealthReportAsync(ct);
        return Ok(result);
    }

    [HttpPost("audit/global-query")]
    public async Task<IActionResult> RunGlobalAuditQuery([FromBody] GlobalAuditRequest req, CancellationToken ct = default)
    {
        var result = await _globalAudit.QueryGlobalAuditAsync(req.Query, req.Scope, ct);
        return Ok(result);
    }

    [HttpGet("audit/trail/{entityId}")]
    public async Task<IActionResult> GetAuditTrail(string entityId, [FromQuery] DateTime? from, [FromQuery] DateTime? to, CancellationToken ct = default)
    {
        var result = await _globalAudit.GetGlobalAuditTrailAsync(entityId, from ?? DateTime.UtcNow.AddDays(-7), to ?? DateTime.UtcNow, ct);
        return Ok(result);
    }

    [HttpGet("financial-visibility/{entityId}")]
    public async Task<IActionResult> GetFinancialVisibility(string entityId, CancellationToken ct = default)
    {
        var result = await _omniView.GetFinancialVisibilityReportAsync(entityId, ct);
        return Ok(result);
    }

    [HttpGet("chain-visibility/{chainId}")]
    public async Task<IActionResult> GetChainVisibility(string chainId, CancellationToken ct = default)
    {
        var result = await _omniView.GetChainVisibilityReportAsync(chainId, ct);
        return Ok(result);
    }

    [HttpGet("metrics-dashboard")]
    public async Task<IActionResult> GetMetricsDashboard(CancellationToken ct = default)
    {
        var result = await _omniView.GetUniversalMetricsDashboardAsync(ct);
        return Ok(result);
    }

    [HttpPost("audit/proof")]
    public async Task<IActionResult> GenerateAuditProof([FromBody] AuditProofRequest req, CancellationToken ct = default)
    {
        var result = await _globalAudit.GenerateAuditProofPackageAsync(req.EntityId, req.AuditIds, ct);
        return Ok(result);
    }
}

public class SymbolicAuditRequest
{
    public string EntityId { get; set; } = string.Empty;
    public string AuditScope { get; set; } = "FULL";
}

public class GlobalAuditRequest
{
    public string Query { get; set; } = string.Empty;
    public string Scope { get; set; } = "UNIVERSAL";
}

public class AuditProofRequest
{
    public string EntityId { get; set; } = string.Empty;
    public string[] AuditIds { get; set; } = Array.Empty<string>();
}
