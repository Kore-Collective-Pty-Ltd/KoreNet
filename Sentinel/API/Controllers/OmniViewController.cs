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
    public async Task<IActionResult> CaptureGlobalSnapshot(CancellationToken ct = default)
    {
        var result = await _omniView.CaptureGlobalSnapshotAsync(ct);
        return Ok(result);
    }

    [HttpGet("fleet-status")]
    public async Task<IActionResult> GetFleetStatus(CancellationToken ct = default)
    {
        var result = await _omniView.GetFullFleetStatusAsync(ct);
        return Ok(result);
    }

    [HttpPost("audit-universe")]
    public async Task<IActionResult> QueryAuditUniverse([FromBody] AuditUniverseQuery query, CancellationToken ct = default)
    {
        var result = await _omniView.QueryAuditUniverseAsync(query, ct);
        return Ok(result);
    }

    [HttpGet("cross-system-trace/{correlationId}")]
    public async Task<IActionResult> CrossSystemTrace(string correlationId, CancellationToken ct = default)
    {
        var result = await _omniView.TraceAcrossSystemsAsync(correlationId, ct);
        return Ok(result);
    }

    [HttpGet("alerts")]
    public async Task<IActionResult> GetAlerts(CancellationToken ct = default)
    {
        var result = await _omniView.GetRealTimeAlertMatrixAsync(ct);
        return Ok(result);
    }

    [HttpGet("sovereign-intel/{jurisdictionCode}")]
    public async Task<IActionResult> GetSovereignIntelFeed(string jurisdictionCode, CancellationToken ct = default)
    {
        var result = await _omniView.GetSovereignIntelligenceFeedAsync(jurisdictionCode, ct);
        return Ok(result);
    }

    [HttpPost("symbolic-audit")]
    public async Task<IActionResult> RunSymbolicAudit([FromBody] SymbolicAuditRequest req, CancellationToken ct = default)
    {
        var result = await _omniView.RunSymbolicAuditAsync(req, ct);
        return Ok(result);
    }

    [HttpGet("compliance-universe")]
    public async Task<IActionResult> GetComplianceUniverse(CancellationToken ct = default)
    {
        var result = await _omniView.GetComplianceUniverseAsync(ct);
        return Ok(result);
    }

    [HttpGet("entity-graph/{rootEntityId}")]
    public async Task<IActionResult> BuildEntityRelationshipGraph(string rootEntityId, [FromQuery] int depth = 5, CancellationToken ct = default)
    {
        var result = await _omniView.BuildEntityRelationshipGraphAsync(rootEntityId, depth, ct);
        return Ok(result);
    }

    [HttpGet("omega-health")]
    public async Task<IActionResult> GetOmegaSystemHealth(CancellationToken ct = default)
    {
        var result = await _omniView.GetOmegaSystemHealthAsync(ct);
        return Ok(result);
    }

    [HttpPost("scan")]
    public async Task<IActionResult> ExecuteParallelScan([FromBody] ParallelScanConfig config, CancellationToken ct = default)
    {
        var result = await _omniView.ExecuteParallelSystemScanAsync(config, ct);
        return Ok(result);
    }

    [HttpPost("audit-trail")]
    public async Task<IActionResult> GetGlobalAuditTrail([FromBody] GlobalAuditQuery query, CancellationToken ct = default)
    {
        var result = await _omniView.GetGlobalAuditTrailAsync(query, ct);
        return Ok(result);
    }

    [HttpGet("threat-intel")]
    public async Task<IActionResult> GetThreatIntelMatrix(CancellationToken ct = default)
    {
        var result = await _omniView.GetThreatIntelligenceMatrixAsync(ct);
        return Ok(result);
    }

    [HttpGet("financial-visibility")]
    public async Task<IActionResult> GetGlobalFinancialVisibility(CancellationToken ct = default)
    {
        var result = await _omniView.GetGlobalFinancialVisibilityAsync(ct);
        return Ok(result);
    }

    [HttpGet("agent-activity")]
    public async Task<IActionResult> GetAgentActivityFeed([FromQuery] string? agentId = null, CancellationToken ct = default)
    {
        var result = await _omniView.GetAgentActivityFeedAsync(agentId, ct);
        return Ok(result);
    }

    [HttpGet("persona-activity/{personaType}")]
    public async Task<IActionResult> GetPersonaActivityReport(string personaType, CancellationToken ct = default)
    {
        var result = await _omniView.GetPersonaActivityReportAsync(personaType, ct);
        return Ok(result);
    }

    [HttpPost("stream/open")]
    public async Task<IActionResult> OpenLiveStream([FromBody] OmniViewStreamConfig config, CancellationToken ct = default)
    {
        var result = await _omniView.OpenLiveStreamAsync(config, ct);
        return Ok(result);
    }

    [HttpGet("chain-visibility/{chainId}")]
    public async Task<IActionResult> GetChainVisibilityReport(string chainId, CancellationToken ct = default)
    {
        var result = await _omniView.GetChainVisibilityReportAsync(chainId, ct);
        return Ok(result);
    }

    [HttpGet("metrics-dashboard")]
    public async Task<IActionResult> GetUniversalMetricsDashboard(CancellationToken ct = default)
    {
        var result = await _omniView.GetUniversalMetricsDashboardAsync(ct);
        return Ok(result);
    }

    [HttpPost("audit/proof/{entityId}")]
    public async Task<IActionResult> GenerateAuditProofPackage(string entityId, [FromBody] AuditProofRangeRequest req, CancellationToken ct = default)
    {
        var result = await _omniView.GenerateAuditProofPackageAsync(entityId, req.From, req.To, ct);
        return Ok(result);
    }

    // GlobalAudit endpoints
    [HttpPost("audit/record")]
    public async Task<IActionResult> RecordAuditEvent([FromBody] AuditEvent evt, CancellationToken ct = default)
    {
        var result = await _globalAudit.RecordAuditEventAsync(evt, ct);
        return Ok(result);
    }

    [HttpPost("audit/batch-record")]
    public async Task<IActionResult> BatchRecordAuditEvents([FromBody] AuditEvent[] events, CancellationToken ct = default)
    {
        var result = await _globalAudit.BatchRecordAuditEventsAsync(events, ct);
        return Ok(result);
    }

    [HttpGet("audit/{auditId}/verify")]
    public async Task<IActionResult> VerifyAuditIntegrity(string auditId, CancellationToken ct = default)
    {
        var result = await _globalAudit.VerifyAuditIntegrityAsync(auditId, ct);
        return Ok(result);
    }

    [HttpPost("audit/search")]
    public async Task<IActionResult> SearchAuditRecords([FromBody] AuditSearchQuery query, CancellationToken ct = default)
    {
        var result = await _globalAudit.SearchAuditRecordsAsync(query, ct);
        return Ok(result);
    }

    [HttpGet("audit/{entityId}/summary")]
    public async Task<IActionResult> GetAuditSummaryReport(string entityId, [FromQuery] DateTime? from, [FromQuery] DateTime? to, CancellationToken ct = default)
    {
        var result = await _globalAudit.GenerateSummaryReportAsync(entityId, from ?? DateTime.UtcNow.AddDays(-30), to ?? DateTime.UtcNow, ct);
        return Ok(result);
    }

    [HttpPost("audit/cross-border")]
    public async Task<IActionResult> GenerateCrossBorderAudit([FromBody] CrossBorderAuditRequest req, CancellationToken ct = default)
    {
        var result = await _globalAudit.GenerateCrossBorderAuditAsync(req.Jurisdictions, req.From, req.To, ct);
        return Ok(result);
    }

    [HttpPost("audit/regulatory-submission")]
    public async Task<IActionResult> PrepareRegulatorySubmission([FromBody] RegulatorySubmissionRequest req, CancellationToken ct = default)
    {
        var result = await _globalAudit.PrepareRegulatorySubmissionAsync(req, ct);
        return Ok(result);
    }

    [HttpPost("audit/{auditId}/alert")]
    public async Task<IActionResult> TriggerAuditAlert(string auditId, [FromBody] AuditAlertBody req, CancellationToken ct = default)
    {
        var result = await _globalAudit.TriggerAuditAlertAsync(auditId, req.AlertType, ct);
        return Ok(result);
    }

    [HttpGet("audit/{entityId}/chain-map")]
    public async Task<IActionResult> MapAuditChain(string entityId, CancellationToken ct = default)
    {
        var result = await _globalAudit.MapAuditChainAsync(entityId, ct);
        return Ok(result);
    }

    [HttpPost("audit/archive")]
    public async Task<IActionResult> ArchiveAuditRecords([FromBody] AuditArchiveRequest req, CancellationToken ct = default)
    {
        var result = await _globalAudit.ArchiveAuditRecordsAsync(req, ct);
        return Ok(result);
    }
}

public class AuditProofRangeRequest
{
    public DateTime From { get; set; }
    public DateTime To { get; set; }
}

public class CrossBorderAuditRequest
{
    public string[] Jurisdictions { get; set; } = Array.Empty<string>();
    public DateTime From { get; set; }
    public DateTime To { get; set; }
}

public class AuditAlertBody
{
    public string AlertType { get; set; } = string.Empty;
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
