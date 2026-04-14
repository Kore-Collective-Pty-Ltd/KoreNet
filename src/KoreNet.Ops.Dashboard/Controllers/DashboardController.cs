namespace KoreNet.Ops.Dashboard.Controllers;

using KoreNet.Ops.Dashboard.Models;
using KoreNet.Ops.Dashboard.Services;
using KoreNet.Ops.Domain.Configuration;
using KoreNet.Ops.Domain.Interfaces;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Options;

[ApiController]
[Route("api/v1/dashboard")]
public sealed class DashboardController : ControllerBase
{
    private readonly IConnectorScorecardEngine _scorecardEngine;
    private readonly IConnectorCertificationGate _certificationGate;
    private readonly IRollingSlaEngine _rollingSlaEngine;
    private readonly IConnectorTelemetryStore _telemetryStore;
    private readonly QueueHealthService _queueHealthService;
    private readonly ConnectorCertificationOptions _certOptions;

    public DashboardController(
        IConnectorScorecardEngine scorecardEngine,
        IConnectorCertificationGate certificationGate,
        IRollingSlaEngine rollingSlaEngine,
        IConnectorTelemetryStore telemetryStore,
        QueueHealthService queueHealthService,
        IOptions<ConnectorCertificationOptions> certOptions)
    {
        _scorecardEngine = scorecardEngine;
        _certificationGate = certificationGate;
        _rollingSlaEngine = rollingSlaEngine;
        _telemetryStore = telemetryStore;
        _queueHealthService = queueHealthService;
        _certOptions = certOptions.Value;
    }

    /// <summary>
    /// Get Kpis.
    /// </summary>
    /// <param name="ct">The ct parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("kpis")]
    [ProducesResponseType(typeof(KpiSummary), 200)]
    public async Task<IActionResult> GetKpis(CancellationToken ct)
    {
        var queueHealth = await _queueHealthService.GetHealthAsync(ct);
        var kpi = new KpiSummary
        {
            Timestamp = DateTimeOffset.UtcNow,
            ActiveQueues = queueHealth.Count,
            HealthyQueues = queueHealth.Count(q => q.IsHealthy),
            UnhealthyQueues = queueHealth.Count(q => !q.IsHealthy),
            TotalMessageCount = queueHealth.Where(q => q.ActiveMessageCount >= 0).Sum(q => q.ActiveMessageCount)
        };

        return Ok(kpi);
    }

    /// <summary>
    /// Get Queue Health.
    /// </summary>
    /// <param name="ct">The ct parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("queues")]
    [ProducesResponseType(typeof(List<QueueHealthStatus>), 200)]
    public async Task<IActionResult> GetQueueHealth(CancellationToken ct)
    {
        var health = await _queueHealthService.GetHealthAsync(ct);
        return Ok(health);
    }

    /// <summary>
    /// Get Connector Governance.
    /// </summary>
    /// <param name="connectorId">The unique identifier.</param>
    /// <param name="ct">The ct parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("connectors/{connectorId}/governance")]
    [ProducesResponseType(typeof(ConnectorGovernanceStatus), 200)]
    public async Task<IActionResult> GetConnectorGovernance(string connectorId, CancellationToken ct)
    {
        var certification = await _certificationGate.EvaluateAsync(connectorId, ct);
        var scorecard = await _scorecardEngine.ComputeAsync(connectorId, ct);
        var sla = await _rollingSlaEngine.ComputeAsync(connectorId, ct);

        var status = new ConnectorGovernanceStatus
        {
            ConnectorId = connectorId,
            CertificationPassed = certification.Passed,
            FailedChecks = certification.FailedChecks.Select(c => c.CheckType.ToString()).ToList(),
            OverallScore = scorecard.OverallScore,
            MinimumScoreRequired = _certOptions.MinimumExecutionScore,
            RollingSlaScore = sla.Score,
            SlaSampleCount = sla.SampleCount,
            EvaluatedAt = DateTimeOffset.UtcNow
        };

        return Ok(status);
    }

    /// <summary>
    /// Get Connector Scorecard.
    /// </summary>
    /// <param name="connectorId">The unique identifier.</param>
    /// <param name="ct">The ct parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("connectors/{connectorId}/scorecard")]
    [ProducesResponseType(typeof(Domain.Models.ScorecardResult), 200)]
    public async Task<IActionResult> GetConnectorScorecard(string connectorId, CancellationToken ct)
    {
        var scorecard = await _scorecardEngine.ComputeAsync(connectorId, ct);
        return Ok(scorecard);
    }
}
