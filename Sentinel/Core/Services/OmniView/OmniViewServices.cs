using System;
using System.Collections.Generic;
using System.Net.Http;
using System.Net.Http.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;

namespace Sentinel.Core.Services.OmniView;

public class UniversalOmniViewService : IUniversalOmniViewService
{
    private readonly HttpClient _http;
    private readonly ILogger<UniversalOmniViewService> _logger;
    private readonly string _endpoint;

    public UniversalOmniViewService(HttpClient http, ILogger<UniversalOmniViewService> logger)
    {
        _http = http;
        _logger = logger;
        _endpoint = Environment.GetEnvironmentVariable("OMNIVIEW_ENDPOINT")
            ?? throw new InvalidOperationException("OMNIVIEW_ENDPOINT is not configured.");
    }

    public async Task<OmniViewSnapshot> CaptureGlobalSnapshotAsync(CancellationToken ct = default)
    {
        var resp = await _http.GetAsync($"{_endpoint}/snapshot", ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<OmniViewSnapshot>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from global snapshot.");
    }

    public async Task<FleetStatusMatrix> GetFullFleetStatusAsync(CancellationToken ct = default)
    {
        var resp = await _http.GetAsync($"{_endpoint}/fleet-status", ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<FleetStatusMatrix>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from fleet status.");
    }

    public async Task<AuditUniverseResult> QueryAuditUniverseAsync(AuditUniverseQuery query, CancellationToken ct = default)
    {
        var resp = await _http.PostAsJsonAsync($"{_endpoint}/audit-universe", query, ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<AuditUniverseResult>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from audit universe.");
    }

    public async Task<CrossSystemTraceResult> TraceAcrossSystemsAsync(string correlationId, CancellationToken ct = default)
    {
        var resp = await _http.GetAsync($"{_endpoint}/cross-system-trace/{correlationId}", ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<CrossSystemTraceResult>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from cross-system trace.");
    }

    public async Task<RealTimeAlertMatrix> GetRealTimeAlertMatrixAsync(CancellationToken ct = default)
    {
        var resp = await _http.GetAsync($"{_endpoint}/alerts", ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<RealTimeAlertMatrix>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from alert matrix.");
    }

    public async Task<SovereignIntelFeed> GetSovereignIntelligenceFeedAsync(string jurisdictionCode, CancellationToken ct = default)
    {
        var resp = await _http.GetAsync($"{_endpoint}/sovereign-intel/{jurisdictionCode}", ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<SovereignIntelFeed>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from sovereign intel feed.");
    }

    public async Task<SymbolicAuditResult> RunSymbolicAuditAsync(SymbolicAuditRequest request, CancellationToken ct = default)
    {
        var resp = await _http.PostAsJsonAsync($"{_endpoint}/symbolic-audit", request, ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<SymbolicAuditResult>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from symbolic audit.");
    }

    public async Task<ComplianceUniverseSnapshot> GetComplianceUniverseAsync(CancellationToken ct = default)
    {
        var resp = await _http.GetAsync($"{_endpoint}/compliance-universe", ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<ComplianceUniverseSnapshot>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from compliance universe.");
    }

    public async Task<EntityGraphResult> BuildEntityRelationshipGraphAsync(string rootEntityId, int depth = 5, CancellationToken ct = default)
    {
        var resp = await _http.GetAsync($"{_endpoint}/entity-graph/{rootEntityId}?depth={depth}", ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<EntityGraphResult>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from entity graph.");
    }

    public async Task<OmegaHealthReport> GetOmegaSystemHealthAsync(CancellationToken ct = default)
    {
        var resp = await _http.GetAsync($"{_endpoint}/omega-health", ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<OmegaHealthReport>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from omega health.");
    }

    public async Task<ParallelScanResult> ExecuteParallelSystemScanAsync(ParallelScanConfig config, CancellationToken ct = default)
    {
        var resp = await _http.PostAsJsonAsync($"{_endpoint}/scan", config, ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<ParallelScanResult>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from parallel scan.");
    }

    public async Task<GlobalAuditTrail> GetGlobalAuditTrailAsync(GlobalAuditQuery query, CancellationToken ct = default)
    {
        var resp = await _http.PostAsJsonAsync($"{_endpoint}/audit-trail", query, ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<GlobalAuditTrail>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from audit trail.");
    }

    public async Task<ThreatIntelMatrix> GetThreatIntelligenceMatrixAsync(CancellationToken ct = default)
    {
        var resp = await _http.GetAsync($"{_endpoint}/threat-intel", ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<ThreatIntelMatrix>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from threat intel.");
    }

    public async Task<FinancialVisibilityReport> GetGlobalFinancialVisibilityAsync(CancellationToken ct = default)
    {
        var resp = await _http.GetAsync($"{_endpoint}/financial-visibility", ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<FinancialVisibilityReport>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from financial visibility.");
    }

    public async Task<AgentActivityFeed> GetAgentActivityFeedAsync(string? agentId = null, CancellationToken ct = default)
    {
        var url = agentId != null ? $"{_endpoint}/agent-activity/{agentId}" : $"{_endpoint}/agent-activity";
        var resp = await _http.GetAsync(url, ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<AgentActivityFeed>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from agent activity feed.");
    }

    public async Task<PersonaActivityReport> GetPersonaActivityReportAsync(string personaType, CancellationToken ct = default)
    {
        var resp = await _http.GetAsync($"{_endpoint}/persona-activity/{personaType}", ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<PersonaActivityReport>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from persona activity.");
    }

    public async Task<OmniViewStreamSession> OpenLiveStreamAsync(OmniViewStreamConfig config, CancellationToken ct = default)
    {
        var resp = await _http.PostAsJsonAsync($"{_endpoint}/stream/open", config, ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<OmniViewStreamSession>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from live stream.");
    }

    public async Task<ChainVisibilityReport> GetChainVisibilityReportAsync(string chainId, CancellationToken ct = default)
    {
        var resp = await _http.GetAsync($"{_endpoint}/chain-visibility/{chainId}", ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<ChainVisibilityReport>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from chain visibility.");
    }

    public async Task<UniversalMetricsDashboard> GetUniversalMetricsDashboardAsync(CancellationToken ct = default)
    {
        var resp = await _http.GetAsync($"{_endpoint}/metrics-dashboard", ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<UniversalMetricsDashboard>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from metrics dashboard.");
    }

    public async Task<AuditProofPackage> GenerateAuditProofPackageAsync(string entityId, DateTime from, DateTime to, CancellationToken ct = default)
    {
        var resp = await _http.PostAsJsonAsync($"{_endpoint}/audit/proof/{entityId}", new { from, to }, ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<AuditProofPackage>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from audit proof package.");
    }
}

public class GlobalAuditService : IGlobalAuditService
{
    private readonly HttpClient _http;
    private readonly ILogger<GlobalAuditService> _logger;
    private readonly string _endpoint;

    public GlobalAuditService(HttpClient http, ILogger<GlobalAuditService> logger)
    {
        _http = http;
        _logger = logger;
        _endpoint = Environment.GetEnvironmentVariable("OMNIVIEW_ENDPOINT")
            ?? throw new InvalidOperationException("OMNIVIEW_ENDPOINT is not configured.");
    }

    public async Task<ImmutableAuditRecord> RecordAuditEventAsync(AuditEvent evt, CancellationToken ct = default)
    {
        var resp = await _http.PostAsJsonAsync($"{_endpoint}/audit/record", evt, ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<ImmutableAuditRecord>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from audit record.");
    }

    public async Task<ImmutableAuditRecord[]> BatchRecordAuditEventsAsync(AuditEvent[] events, CancellationToken ct = default)
    {
        var resp = await _http.PostAsJsonAsync($"{_endpoint}/audit/batch-record", events, ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<ImmutableAuditRecord[]>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from batch audit record.");
    }

    public async Task<AuditVerificationResult> VerifyAuditIntegrityAsync(string auditId, CancellationToken ct = default)
    {
        var resp = await _http.GetAsync($"{_endpoint}/audit/{auditId}/verify", ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<AuditVerificationResult>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from audit verification.");
    }

    public async Task<AuditSearchResult> SearchAuditRecordsAsync(AuditSearchQuery query, CancellationToken ct = default)
    {
        var resp = await _http.PostAsJsonAsync($"{_endpoint}/audit/search", query, ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<AuditSearchResult>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from audit search.");
    }

    public async Task<AuditSummaryReport> GenerateSummaryReportAsync(string entityId, DateTime from, DateTime to, CancellationToken ct = default)
    {
        var resp = await _http.GetAsync($"{_endpoint}/audit/{entityId}/summary?from={from:O}&to={to:O}", ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<AuditSummaryReport>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from audit summary.");
    }

    public async Task<CrossBorderAuditReport> GenerateCrossBorderAuditAsync(string[] jurisdictions, DateTime from, DateTime to, CancellationToken ct = default)
    {
        var resp = await _http.PostAsJsonAsync($"{_endpoint}/audit/cross-border", new { jurisdictions, from, to }, ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<CrossBorderAuditReport>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from cross-border audit.");
    }

    public async Task<RegulatorySubmissionPackage> PrepareRegulatorySubmissionAsync(RegulatorySubmissionRequest req, CancellationToken ct = default)
    {
        var resp = await _http.PostAsJsonAsync($"{_endpoint}/audit/regulatory-submission", req, ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<RegulatorySubmissionPackage>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from regulatory submission.");
    }

    public async Task<AuditAlertResult> TriggerAuditAlertAsync(string auditId, string alertType, CancellationToken ct = default)
    {
        var resp = await _http.PostAsJsonAsync($"{_endpoint}/audit/{auditId}/alert", new { alertType }, ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<AuditAlertResult>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from audit alert.");
    }

    public async Task<ChainAuditMap> MapAuditChainAsync(string entityId, CancellationToken ct = default)
    {
        var resp = await _http.GetAsync($"{_endpoint}/audit/{entityId}/chain-map", ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<ChainAuditMap>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from audit chain map.");
    }

    public async Task<AuditArchiveResult> ArchiveAuditRecordsAsync(AuditArchiveRequest req, CancellationToken ct = default)
    {
        var resp = await _http.PostAsJsonAsync($"{_endpoint}/audit/archive", req, ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<AuditArchiveResult>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from audit archive.");
    }
}

public class UniversalOmniViewService : IUniversalOmniViewService
{
    private readonly HttpClient _http;
    private readonly ILogger<UniversalOmniViewService> _logger;
    private readonly string _endpoint;

    public UniversalOmniViewService(HttpClient http, ILogger<UniversalOmniViewService> logger)
    {
        _http = http;
        _logger = logger;
        _endpoint = Environment.GetEnvironmentVariable("OMNIVIEW_ENDPOINT")
            ?? throw new InvalidOperationException("OMNIVIEW_ENDPOINT is not configured.");
    }

    public async Task<OmniViewSnapshot> GetUniversalSnapshotAsync(string scope, CancellationToken ct = default)
    {
        var resp = await _http.GetAsync($"{_endpoint}/omniview/snapshot?scope={scope}", ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<OmniViewSnapshot>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from OmniView snapshot.");
    }

    public async Task<FleetStatusMatrix> GetFleetStatusMatrixAsync(CancellationToken ct = default)
    {
        var resp = await _http.GetAsync($"{_endpoint}/omniview/fleet-status", ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<FleetStatusMatrix>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from fleet status.");
    }

    public async Task<AuditUniverseResult> QueryAuditUniverseAsync(string classification, CancellationToken ct = default)
    {
        var resp = await _http.GetAsync($"{_endpoint}/omniview/audit-universe?classification={classification}", ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<AuditUniverseResult>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from audit universe.");
    }

    public async Task<CrossSystemTraceResult> CrossSystemTraceAsync(string entityId, CancellationToken ct = default)
    {
        var resp = await _http.GetAsync($"{_endpoint}/omniview/cross-system-trace/{entityId}", ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<CrossSystemTraceResult>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from cross-system trace.");
    }

    public async Task<RealTimeAlertMatrix> GetRealTimeAlertMatrixAsync(CancellationToken ct = default)
    {
        var resp = await _http.GetAsync($"{_endpoint}/omniview/alerts", ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<RealTimeAlertMatrix>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from alert matrix.");
    }

    public async Task<SovereignIntelFeed> GetSovereignIntelFeedAsync(string entityId, CancellationToken ct = default)
    {
        var resp = await _http.GetAsync($"{_endpoint}/omniview/sovereign-intel/{entityId}", ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<SovereignIntelFeed>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from sovereign intel.");
    }

    public async Task<SymbolicAuditResult> RunSymbolicAuditAsync(string entityId, string auditScope, CancellationToken ct = default)
    {
        var resp = await _http.PostAsJsonAsync($"{_endpoint}/omniview/symbolic-audit", new { entityId, auditScope }, ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<SymbolicAuditResult>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from symbolic audit.");
    }

    public async Task<ComplianceUniverseSnapshot> GetComplianceUniverseSnapshotAsync(CancellationToken ct = default)
    {
        var resp = await _http.GetAsync($"{_endpoint}/omniview/compliance-universe", ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<ComplianceUniverseSnapshot>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from compliance universe.");
    }

    public async Task<EntityGraphResult> GetEntityGraphAsync(string entityId, CancellationToken ct = default)
    {
        var resp = await _http.GetAsync($"{_endpoint}/omniview/entity-graph/{entityId}", ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<EntityGraphResult>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from entity graph.");
    }

    public async Task<OmegaHealthReport> GetOmegaHealthReportAsync(CancellationToken ct = default)
    {
        var resp = await _http.GetAsync($"{_endpoint}/omniview/omega-health", ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<OmegaHealthReport>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from omega health.");
    }

    public async Task<ParallelScanResult> RunParallelScanAsync(ParallelScanConfig config, CancellationToken ct = default)
    {
        var resp = await _http.PostAsJsonAsync($"{_endpoint}/omniview/scan", config, ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<ParallelScanResult>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from parallel scan.");
    }

    public async Task<GlobalAuditTrail> GetGlobalAuditTrailAsync(string entityId, CancellationToken ct = default)
    {
        var resp = await _http.GetAsync($"{_endpoint}/omniview/audit-trail/{entityId}", ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<GlobalAuditTrail>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from audit trail.");
    }

    public async Task<ThreatIntelMatrix> GetThreatIntelMatrixAsync(CancellationToken ct = default)
    {
        var resp = await _http.GetAsync($"{_endpoint}/omniview/threat-intel", ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<ThreatIntelMatrix>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from threat intel.");
    }

    public async Task<FinancialVisibilityReport> GetFinancialVisibilityReportAsync(string entityId, CancellationToken ct = default)
    {
        var resp = await _http.GetAsync($"{_endpoint}/omniview/financial-visibility/{entityId}", ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<FinancialVisibilityReport>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from financial visibility.");
    }

    public async Task<AgentActivityFeed> GetAgentActivityFeedAsync(CancellationToken ct = default)
    {
        var resp = await _http.GetAsync($"{_endpoint}/omniview/agent-activity", ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<AgentActivityFeed>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from agent activity.");
    }

    public async Task<PersonaActivityReport> GetPersonaActivityReportAsync(string personaId, CancellationToken ct = default)
    {
        var resp = await _http.GetAsync($"{_endpoint}/omniview/persona-activity/{personaId}", ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<PersonaActivityReport>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from persona activity.");
    }

    public async Task<OmniViewStreamSession> StartStreamSessionAsync(string entityId, CancellationToken ct = default)
    {
        var resp = await _http.PostAsJsonAsync($"{_endpoint}/omniview/stream/start", new { entityId }, ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<OmniViewStreamSession>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from stream session.");
    }

    public async Task<ChainVisibilityReport> GetChainVisibilityReportAsync(string chainId, CancellationToken ct = default)
    {
        var resp = await _http.GetAsync($"{_endpoint}/omniview/chain-visibility/{chainId}", ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<ChainVisibilityReport>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from chain visibility.");
    }

    public async Task<UniversalMetricsDashboard> GetUniversalMetricsDashboardAsync(CancellationToken ct = default)
    {
        var resp = await _http.GetAsync($"{_endpoint}/omniview/metrics-dashboard", ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<UniversalMetricsDashboard>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from metrics dashboard.");
    }

    public async Task<AuditProofPackage> GenerateAuditProofPackageAsync(string entityId, string[] auditIds, CancellationToken ct = default)
    {
        var resp = await _http.PostAsJsonAsync($"{_endpoint}/omniview/audit-proof", new { entityId, auditIds }, ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<AuditProofPackage>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from audit proof package.");
    }
}

public class GlobalAuditService : IGlobalAuditService
{
    private readonly HttpClient _http;
    private readonly ILogger<GlobalAuditService> _logger;
    private readonly string _endpoint;

    public GlobalAuditService(HttpClient http, ILogger<GlobalAuditService> logger)
    {
        _http = http;
        _logger = logger;
        _endpoint = Environment.GetEnvironmentVariable("OMNIVIEW_ENDPOINT")
            ?? throw new InvalidOperationException("OMNIVIEW_ENDPOINT is not configured.");
    }

    public async Task<UniversalAuditRecord> RecordUniversalAuditEventAsync(UniversalAuditRecord record, CancellationToken ct = default)
    {
        var resp = await _http.PostAsJsonAsync($"{_endpoint}/audit/record", record, ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<UniversalAuditRecord>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from audit record.");
    }

    public async Task<GlobalAuditTrail> GetGlobalAuditTrailAsync(string entityId, DateTime from, DateTime to, CancellationToken ct = default)
    {
        var resp = await _http.GetAsync($"{_endpoint}/audit/trail/{entityId}?from={from:O}&to={to:O}", ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<GlobalAuditTrail>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from audit trail.");
    }

    public async Task<AuditUniverseResult> QueryGlobalAuditAsync(string query, string scope, CancellationToken ct = default)
    {
        var resp = await _http.PostAsJsonAsync($"{_endpoint}/audit/query", new { query, scope }, ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<AuditUniverseResult>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from global audit query.");
    }

    public async Task<AuditVerificationResult> VerifyAuditIntegrityAsync(string auditId, CancellationToken ct = default)
    {
        var resp = await _http.GetAsync($"{_endpoint}/audit/verify/{auditId}", ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<AuditVerificationResult>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from audit verification.");
    }

    public async Task<ImmutableAuditRecord> GetImmutableAuditRecordAsync(string auditId, CancellationToken ct = default)
    {
        var resp = await _http.GetAsync($"{_endpoint}/audit/immutable/{auditId}", ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<ImmutableAuditRecord>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from immutable audit record.");
    }

    public async Task<RegulatorySubmissionPackage> PrepareRegulatorySubmissionAsync(string entityId, string framework, CancellationToken ct = default)
    {
        var resp = await _http.PostAsJsonAsync($"{_endpoint}/audit/regulatory-submission", new { entityId, framework }, ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<RegulatorySubmissionPackage>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from regulatory submission.");
    }

    public async Task<AuditProofPackage> GenerateAuditProofPackageAsync(string entityId, string[] auditIds, CancellationToken ct = default)
    {
        var resp = await _http.PostAsJsonAsync($"{_endpoint}/audit/proof", new { entityId, auditIds }, ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<AuditProofPackage>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from audit proof package.");
    }

    public async Task<CrossSystemTraceResult> TraceAcrossSystemsAsync(string entityId, string[] systemIds, CancellationToken ct = default)
    {
        var resp = await _http.PostAsJsonAsync($"{_endpoint}/audit/cross-system-trace", new { entityId, systemIds }, ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<CrossSystemTraceResult>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from cross-system trace.");
    }

    public async Task<ComplianceUniverseSnapshot> GetComplianceUniverseSnapshotAsync(CancellationToken ct = default)
    {
        var resp = await _http.GetAsync($"{_endpoint}/audit/compliance-universe", ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<ComplianceUniverseSnapshot>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from compliance universe.");
    }

    public async Task<SymbolicAuditResult> RunSymbolicAuditAsync(string entityId, string auditScope, CancellationToken ct = default)
    {
        var resp = await _http.PostAsJsonAsync($"{_endpoint}/audit/symbolic", new { entityId, auditScope }, ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<SymbolicAuditResult>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from symbolic audit.");
    }
}
