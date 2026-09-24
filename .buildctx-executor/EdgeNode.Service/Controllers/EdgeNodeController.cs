using KoreNet.EdgeNode.Models;
using KoreNet.EdgeNode.Services;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace KoreNet.EdgeNode.Controllers;

[ApiController]
[Route("api/v1/edge")]
[Authorize]
public sealed class EdgeNodeController : ControllerBase
{
    private readonly ITransactionRelay _transactionRelay;
    private readonly IEdgeNodeHealthMonitor _healthMonitor;
    private readonly IDataSovereigntyGuard _dataSovereignty;
    private readonly IComplianceEngine _compliance;
    private readonly ILogger<EdgeNodeController> _logger;

    public EdgeNodeController(
        ITransactionRelay transactionRelay,
        IEdgeNodeHealthMonitor healthMonitor,
        IDataSovereigntyGuard dataSovereignty,
        IComplianceEngine compliance,
        ILogger<EdgeNodeController> logger)
    {
        _transactionRelay = transactionRelay;
        _healthMonitor = healthMonitor;
        _dataSovereignty = dataSovereignty;
        _compliance = compliance;
        _logger = logger;
    }

    [HttpPost("transactions/relay")]
    [Authorize(Policy = "BankOperator")]
    public async Task<ActionResult<TransactionRelayResponse>> RelayTransaction(
        [FromBody] TransactionRelayRequest request)
    {
        var response = await _transactionRelay.RelayTransactionAsync(request);

        return response.Status switch
        {
            "RELAYED" => Ok(response),
            "COMPLIANCE_FAILED" => UnprocessableEntity(response),
            "SOVEREIGNTY_BLOCKED" => StatusCode(451, response),
            "JURISDICTION_ROUTING_FAILED" => StatusCode(451, response),
            "RATE_LIMITED" => StatusCode(429, response),
            "POLICY_BLOCKED" => StatusCode(StatusCodes.Status403Forbidden, response),
            _ => StatusCode(502, response)
        };
    }

    [HttpPost("transactions/relay/batch")]
    [Authorize(Policy = "BankOperator")]
    public async Task<ActionResult<IReadOnlyList<TransactionRelayResponse>>> RelayBatch(
        [FromBody] IReadOnlyList<TransactionRelayRequest> requests)
    {
        if (requests.Count > 1000)
            return BadRequest("Batch size exceeds maximum of 1000 transactions");

        var responses = await _transactionRelay.RelayBatchAsync(requests);
        return Ok(responses);
    }

    [HttpGet("status")]
    public ActionResult<EdgeNodeStatus> GetStatus()
    {
        var status = _healthMonitor.GetFullStatus();
        return Ok(status);
    }

    [HttpGet("metrics")]
    public ActionResult<TransactionRelayMetrics> GetMetrics()
    {
        var metrics = _transactionRelay.GetMetrics();
        return Ok(metrics);
    }

    [HttpGet("compliance/status")]
    [Authorize(Policy = "ComplianceOfficer")]
    public ActionResult<ComplianceStatus> GetComplianceStatus()
    {
        var status = _compliance.GetCurrentStatus();
        return Ok(status);
    }

    [HttpPost("compliance/validate")]
    [Authorize(Policy = "ComplianceOfficer")]
    public async Task<ActionResult<ComplianceResult>> ValidateTransaction(
        [FromBody] TransactionRelayRequest request)
    {
        var result = await _compliance.ValidateTransactionAsync(request);
        return Ok(result);
    }

    [HttpGet("sovereignty/audit")]
    [Authorize(Policy = "ComplianceOfficer")]
    public ActionResult<IReadOnlyList<DataSovereigntyAuditEntry>> GetSovereigntyAudit(
        [FromQuery] int count = 100)
    {
        var entries = _dataSovereignty.GetRecentAuditEntries(count);
        return Ok(entries);
    }

    [HttpPost("sovereignty/audit")]
    [Authorize(Policy = "ComplianceOfficer")]
    public async Task<ActionResult<DataSovereigntyAuditEntry>> RecordAudit(
        [FromBody] AuditRequest request)
    {
        var entry = await _dataSovereignty.AuditDataAccessAsync(
            request.Action, request.DataClassification, request.OperatorId);
        return Ok(entry);
    }
}

public sealed record AuditRequest(string Action, string DataClassification, string OperatorId);
