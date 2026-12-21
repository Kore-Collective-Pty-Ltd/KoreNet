using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Sentinel.Core.Services.Expert.EnterpriseGrade;
using System;
using System.Threading;
using System.Threading.Tasks;

namespace SentinelWebApi.Controllers;

[ApiController]
[Route("api/[controller]")]
[Authorize]
public class EnterpriseIntegrationController : ControllerBase
{
    private readonly IEnterpriseIntegrationService _integration;
    private readonly IEnterpriseGovernanceService _governance;

    public EnterpriseIntegrationController(
        IEnterpriseIntegrationService integration,
        IEnterpriseGovernanceService governance)
    {
        _integration = integration;
        _governance = governance;
    }

    // ════════ Enterprise Integration ════════

    /// <summary>Integrate with ERP system (SAP, Oracle, NetSuite).</summary>
    [HttpPost("erp/integrate")]
    public async Task<IActionResult> IntegrateWithERP([FromBody] ERPIntegrationRequest request, CancellationToken ct)
    {
        if (string.IsNullOrEmpty(request?.ERPSystem))
            return BadRequest(new { error = "ERPSystem is required" });
        if (string.IsNullOrEmpty(request.IntegrationType))
            return BadRequest(new { error = "IntegrationType is required" });
        try
        {
            var result = await _integration.IntegrateWithERPAsync(request, ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>Integrate with CRM system (Salesforce, Dynamics, HubSpot).</summary>
    [HttpPost("crm/integrate")]
    public async Task<IActionResult> IntegrateWithCRM([FromBody] CRMIntegrationRequest request, CancellationToken ct)
    {
        if (string.IsNullOrEmpty(request?.CRMSystem))
            return BadRequest(new { error = "CRMSystem is required" });
        if (string.IsNullOrEmpty(request.Operation))
            return BadRequest(new { error = "Operation is required" });
        try
        {
            var result = await _integration.IntegrateWithCRMAsync(request, ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>Integrate with banking core system (Temenos, FIS, Oracle FLEXCUBE).</summary>
    [HttpPost("banking-core/integrate")]
    public async Task<IActionResult> IntegrateWithBankingCore([FromBody] BankingCoreRequest request, CancellationToken ct)
    {
        if (string.IsNullOrEmpty(request?.CoreSystem))
            return BadRequest(new { error = "CoreSystem is required" });
        if (string.IsNullOrEmpty(request.TransactionType))
            return BadRequest(new { error = "TransactionType is required" });
        try
        {
            var result = await _integration.IntegrateWithBankingCoreAsync(request, ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>Generate regulatory report (FinCEN, FATF, Basel III).</summary>
    [HttpPost("regulatory/report")]
    public async Task<IActionResult> GenerateRegulatoryReport([FromBody] ReportingRequest request, CancellationToken ct)
    {
        if (string.IsNullOrEmpty(request?.ReportType))
            return BadRequest(new { error = "ReportType is required" });
        if (request.ReportingPeriodStart == default)
            return BadRequest(new { error = "ReportingPeriodStart is required" });
        if (request.ReportingPeriodEnd == default)
            return BadRequest(new { error = "ReportingPeriodEnd is required" });
        try
        {
            var result = await _integration.GenerateRegulatoryReportAsync(request, ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            return StatusCode(500, new { error = ex.Message });
        }
    }

    // ════════ Enterprise Governance ════════

    /// <summary>Enforce a policy on an entity or operation.</summary>
    [HttpPost("governance/policy/enforce")]
    public async Task<IActionResult> EnforcePolicy([FromBody] PolicyEnforcementRequest request, CancellationToken ct)
    {
        if (request == null)
            return BadRequest(new { error = "PolicyEnforcementRequest is required" });
        try
        {
            var result = await _governance.EnforcePolicyAsync(request, ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>Generate audit trail for an entity over a date range.</summary>
    [HttpGet("governance/audit/{entityId}")]
    public async Task<IActionResult> GetAuditTrail(
        string entityId,
        [FromQuery] DateTime startDate,
        [FromQuery] DateTime endDate,
        CancellationToken ct)
    {
        if (string.IsNullOrEmpty(entityId))
            return BadRequest(new { error = "entityId is required" });
        if (startDate == default)
            return BadRequest(new { error = "startDate is required" });
        if (endDate == default)
            return BadRequest(new { error = "endDate is required" });
        try
        {
            var result = await _governance.GenerateAuditTrailAsync(entityId, startDate, endDate, ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>Generate compliance report.</summary>
    [HttpPost("governance/compliance/report")]
    public async Task<IActionResult> GenerateComplianceReport([FromBody] ComplianceReportRequest request, CancellationToken ct)
    {
        if (request == null)
            return BadRequest(new { error = "ComplianceReportRequest is required" });
        try
        {
            var result = await _governance.GenerateComplianceReportAsync(request, ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>Manage data retention policies.</summary>
    [HttpPost("governance/data-retention")]
    public async Task<IActionResult> ManageDataRetention([FromBody] DataRetentionRequest request, CancellationToken ct)
    {
        if (request == null)
            return BadRequest(new { error = "DataRetentionRequest is required" });
        try
        {
            var result = await _governance.ManageDataRetentionAsync(request, ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            return StatusCode(500, new { error = ex.Message });
        }
    }
}
