using KoreOps.PNR.Module.Models;
using KoreOps.PNR.Module.Security;
using KoreOps.PNR.Module.Services;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;

namespace KoreOps.PNR.Module.Controllers;

/// <summary>
/// Emergency Payroll Release (PNR) fail-closed workflow: CRM -> approval -> MT199 -> process acknowledgement -> EFT/pacs.008; bank ACK/NACK is captured after submission.
/// </summary>
[ApiController]
[Route("api/v1/pnr/emergency-payroll")]
[PnrSentinelAuth]
public class PnrEmergencyPayrollController : ControllerBase
{
    private readonly IPnrEmergencyPayrollOrchestrator _orchestrator;
    private readonly ILogger<PnrEmergencyPayrollController> _logger;

    public PnrEmergencyPayrollController(
        IPnrEmergencyPayrollOrchestrator orchestrator,
        ILogger<PnrEmergencyPayrollController> logger)
    {
        _orchestrator = orchestrator;
        _logger = logger;
    }

    [HttpPost("initiate")]
    public async Task<IActionResult> Initiate([FromBody] EmergencyPayrollInitiateRequest request, CancellationToken ct)
    {
        _logger.LogWarning("Emergency payroll initiate requested by {User}", User.Identity?.Name ?? "unknown");
        var result = await _orchestrator.InitiateAsync(request, ct);
        return result.Halted ? StatusCode(503, result) : Ok(result);
    }

    [HttpPost("{ticketId}/approve")]
    public async Task<IActionResult> Approve(string ticketId, [FromBody] EmergencyPayrollApproveRequest request, CancellationToken ct)
    {
        var result = await _orchestrator.RecordApprovalAsync(ticketId, request, ct);
        return result.Halted ? BadRequest(result) : Ok(result);
    }

    [HttpPost("{ticketId}/payslips/delivery")]
    public async Task<IActionResult> RecordPayslipDelivery(
        string ticketId,
        [FromBody] EmergencyPayrollPayslipDeliveryRequest request,
        CancellationToken ct)
    {
        var result = await _orchestrator.RecordPayslipDeliveryAsync(ticketId, request, ct);
        return result.Success ? Ok(result) : BadRequest(result);
    }

    [HttpPost("{ticketId}/mt199/send")]
    public async Task<IActionResult> SendMt199(string ticketId, CancellationToken ct)
    {
        var result = await _orchestrator.SendMt199Async(ticketId, ct);
        return result.Halted ? BadRequest(result) : Ok(result);
    }

    [HttpPost("{ticketId}/mt199/ack")]
    public async Task<IActionResult> RecordMt199Ack(
        string ticketId,
        [FromBody] EmergencyPayrollMt199AckRequest request,
        CancellationToken ct)
    {
        var result = await _orchestrator.RecordMt199AckAsync(ticketId, request, ct);
        return result.Halted ? BadRequest(result) : Ok(result);
    }

    [HttpPost("{ticketId}/execute")]
    public async Task<IActionResult> Execute(string ticketId, CancellationToken ct)
    {
        _logger.LogWarning("Emergency payroll EXECUTE for {TicketId} by {User}", ticketId, User.Identity?.Name);
        var result = await _orchestrator.ExecutePaymentsAsync(ticketId, ct);
        return result.Halted ? StatusCode(503, result) : Ok(result);
    }

    [HttpPost("{ticketId}/verify")]
    public async Task<IActionResult> Verify(string ticketId, CancellationToken ct)
    {
        var result = await _orchestrator.VerifyAsync(ticketId, ct);
        return result.Halted ? BadRequest(result) : Ok(result);
    }

    [HttpGet("{ticketId}")]
    public IActionResult GetStatus(string ticketId)
    {
        var release = _orchestrator.GetRelease(ticketId);
        return release is null ? NotFound(new { error = "Ticket not found", ticketId }) : Ok(release);
    }

    [HttpGet("{ticketId}/report-pack")]
    public IActionResult GetReportPack(string ticketId)
    {
        var pack = _orchestrator.BuildReportPack(ticketId);
        return pack is null ? NotFound(new { error = "Ticket not found", ticketId }) : Ok(pack);
    }

    [HttpGet("{ticketId}/teams-message")]
    public IActionResult GetTeamsMessage(string ticketId, [FromQuery] string cadence = "status")
    {
        var release = _orchestrator.GetRelease(ticketId);
        if (release is null) return NotFound(new { error = "Ticket not found", ticketId });
        return Ok(new { message = _orchestrator.BuildTeamsMessage(release, cadence) });
    }

    [HttpGet("{ticketId}/mt199/text")]
    public IActionResult GetMt199Text(string ticketId)
    {
        var release = _orchestrator.GetRelease(ticketId);
        if (release is null) return NotFound(new { error = "Ticket not found", ticketId });
        if (string.IsNullOrEmpty(release.Mt199Text))
            return BadRequest(new { error = "MT199 not yet generated - POST mt199/send first" });
        return Ok(new { release.Mt199Reference, release.Mt199Text, release.Mt199SentAtUtc });
    }
}
