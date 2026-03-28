using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;
using Sentinel.Inbound.Module.Models;
using Sentinel.Inbound.Module.Services;

namespace Sentinel.Inbound.Module.Controllers;

/// <summary>
/// Sentinel Inbound Non-Posted API Controller.
/// Provides endpoints for processing inbound signals, managing incidents,
/// escalations, evidence packs, regulator briefings, and submissions.
/// </summary>
[ApiController]
[Route("api/sentinel")]
[Produces("application/json")]
public class SentinelInboundController : ControllerBase
{
    private readonly ILogger<SentinelInboundController> _logger;
    private readonly IInboundSignalProcessor _signalProcessor;
    private readonly IViolationDetector _violationDetector;
    private readonly INarrativeChangeDetector _narrativeChangeDetector;
    private readonly IBankEscalationRouter _escalationRouter;
    private readonly IEvidencePackGenerator _evidencePackGenerator;
    private readonly IRegulatorBriefingGenerator _briefingGenerator;
    private readonly IAutoSubmissionHooksService _submissionService;

    public SentinelInboundController(
        ILogger<SentinelInboundController> logger,
        IInboundSignalProcessor signalProcessor,
        IViolationDetector violationDetector,
        INarrativeChangeDetector narrativeChangeDetector,
        IBankEscalationRouter escalationRouter,
        IEvidencePackGenerator evidencePackGenerator,
        IRegulatorBriefingGenerator briefingGenerator,
        IAutoSubmissionHooksService submissionService)
    {
        _logger = logger;
        _signalProcessor = signalProcessor;
        _violationDetector = violationDetector;
        _narrativeChangeDetector = narrativeChangeDetector;
        _escalationRouter = escalationRouter;
        _evidencePackGenerator = evidencePackGenerator;
        _briefingGenerator = briefingGenerator;
        _submissionService = submissionService;
    }

    /// <summary>
    /// Process an inbound settlement signal.
    /// </summary>
    [HttpPost("inbound-signal")]
    [ProducesResponseType(typeof(ProcessingResult), 200)]
    [ProducesResponseType(400)]
    public async Task<IActionResult> ProcessInboundSignal([FromBody] InboundSignalEvent signal)
    {
        if (signal == null)
        {
            return BadRequest("Signal cannot be null");
        }

        if (string.IsNullOrEmpty(signal.KoreId))
        {
            return BadRequest("KoreId is required");
        }

        _logger.LogInformation(
            "Processing inbound signal: EventId={EventId}, KoreId={KoreId}",
            signal.EventId, signal.KoreId);

        var result = await _signalProcessor.ProcessSignalAsync(signal);

        if (!result.Success)
        {
            return BadRequest(result);
        }

        return Ok(result);
    }

    /// <summary>
    /// Get incident by ID.
    /// </summary>
    [HttpGet("incidents/{id:long}")]
    [ProducesResponseType(200)]
    [ProducesResponseType(404)]
    public async Task<IActionResult> GetIncident(long id)
    {
        var incident = await _signalProcessor.GetIncidentByIdAsync(id);
        if (incident == null)
        {
            return NotFound($"Incident {id} not found");
        }

        return Ok(incident);
    }

    /// <summary>
    /// Get incident by KoreId.
    /// </summary>
    [HttpGet("incidents/by-koreid/{koreId}")]
    [ProducesResponseType(200)]
    [ProducesResponseType(404)]
    public async Task<IActionResult> GetIncidentByKoreId(string koreId)
    {
        var incident = await _signalProcessor.GetIncidentByKoreIdAsync(koreId);
        if (incident == null)
        {
            return NotFound($"Incident with KoreId {koreId} not found");
        }

        return Ok(incident);
    }

    /// <summary>
    /// Get incident by UETR.
    /// </summary>
    [HttpGet("incidents/by-uetr/{uetr}")]
    [ProducesResponseType(200)]
    [ProducesResponseType(404)]
    public async Task<IActionResult> GetIncidentByUetr(string uetr)
    {
        var incident = await _signalProcessor.GetIncidentByUetrAsync(uetr);
        if (incident == null)
        {
            return NotFound($"Incident with UETR {uetr} not found");
        }

        return Ok(incident);
    }

    /// <summary>
    /// Check violation status for an incident.
    /// </summary>
    [HttpGet("incidents/{id:long}/violation")]
    [ProducesResponseType(typeof(ViolationResult), 200)]
    [ProducesResponseType(404)]
    public async Task<IActionResult> CheckViolation(long id)
    {
        var result = await _violationDetector.CheckViolationAsync(id);
        if (!result.Success)
        {
            return NotFound(result.ErrorMessage);
        }

        return Ok(result);
    }

    /// <summary>
    /// Mark an incident as violated.
    /// </summary>
    [HttpPost("incidents/{id:long}/violate")]
    [ProducesResponseType(typeof(ViolationResult), 200)]
    [ProducesResponseType(400)]
    public async Task<IActionResult> MarkViolation(long id)
    {
        var result = await _violationDetector.MarkViolationAsync(id);
        if (!result.Success)
        {
            return BadRequest(result);
        }

        return Ok(result);
    }

    /// <summary>
    /// Resolve an incident with a lawful end state.
    /// </summary>
    [HttpPost("incidents/{id:long}/resolve")]
    [ProducesResponseType(typeof(ViolationResult), 200)]
    [ProducesResponseType(400)]
    public async Task<IActionResult> ResolveIncident(long id, [FromBody] ResolveRequest request)
    {
        if (string.IsNullOrEmpty(request?.ResolutionType))
        {
            return BadRequest("ResolutionType is required");
        }

        var result = await _violationDetector.ResolveIncidentAsync(id, request.ResolutionType, request.Notes);
        if (!result.Success)
        {
            return BadRequest(result);
        }

        return Ok(result);
    }

    /// <summary>
    /// Escalate an incident.
    /// </summary>
    [HttpPost("incidents/{id:long}/escalate")]
    [ProducesResponseType(typeof(EscalationResult), 200)]
    [ProducesResponseType(400)]
    public async Task<IActionResult> Escalate(long id, [FromQuery] int level = 1, [FromBody] EscalateRequest? request = null)
    {
        var triggerReason = request?.TriggerReason ?? "Manual escalation";
        var result = await _escalationRouter.EscalateAsync(id, level, triggerReason);

        if (!result.Success)
        {
            return BadRequest(result);
        }

        return Ok(result);
    }

    /// <summary>
    /// Get escalations for an incident.
    /// </summary>
    [HttpGet("incidents/{id:long}/escalations")]
    [ProducesResponseType(200)]
    public async Task<IActionResult> GetEscalations(long id)
    {
        var escalations = await _escalationRouter.GetEscalationsAsync(id);
        return Ok(escalations);
    }

    /// <summary>
    /// Acknowledge an escalation.
    /// </summary>
    [HttpPost("escalations/{escalationId:long}/acknowledge")]
    [ProducesResponseType(200)]
    [ProducesResponseType(400)]
    public async Task<IActionResult> AcknowledgeEscalation(long escalationId, [FromBody] AcknowledgeRequest request)
    {
        if (string.IsNullOrEmpty(request?.AcknowledgedBy))
        {
            return BadRequest("AcknowledgedBy is required");
        }

        var success = await _escalationRouter.AcknowledgeEscalationAsync(escalationId, request.AcknowledgedBy);
        if (!success)
        {
            return BadRequest("Failed to acknowledge escalation");
        }

        return Ok(new { success = true, escalationId, acknowledgedBy = request.AcknowledgedBy });
    }

    /// <summary>
    /// Capture a narrative entry.
    /// </summary>
    [HttpPost("incidents/{id:long}/narratives")]
    [ProducesResponseType(typeof(NarrativeAnalysisResult), 200)]
    [ProducesResponseType(400)]
    public async Task<IActionResult> CaptureNarrative(long id, [FromBody] NarrativeEntry narrative)
    {
        if (narrative == null || string.IsNullOrEmpty(narrative.Text))
        {
            return BadRequest("Narrative text is required");
        }

        narrative.IncidentId = id;
        var result = await _narrativeChangeDetector.CaptureNarrativeAsync(narrative);

        if (!result.Success)
        {
            return BadRequest(result);
        }

        if (result.TriggerEscalation)
        {
            await _escalationRouter.EscalateForNarrativeContradictionAsync(id, result);
        }

        return Ok(result);
    }

    /// <summary>
    /// Get narrative changes for an incident.
    /// </summary>
    [HttpGet("incidents/{id:long}/narrative-changes")]
    [ProducesResponseType(200)]
    public async Task<IActionResult> GetNarrativeChanges(long id)
    {
        var changes = await _narrativeChangeDetector.GetNarrativeChangesAsync(id);
        return Ok(changes);
    }

    /// <summary>
    /// Generate evidence pack for an incident.
    /// </summary>
    [HttpPost("incidents/{id:long}/evidence-pack")]
    [ProducesResponseType(typeof(EvidencePackResult), 200)]
    [ProducesResponseType(400)]
    public async Task<IActionResult> GenerateEvidencePack(long id)
    {
        var result = await _evidencePackGenerator.GenerateEvidencePackAsync(id);
        if (!result.Success)
        {
            return BadRequest(result);
        }

        return Ok(result);
    }

    /// <summary>
    /// Get evidence pack JSON for an incident.
    /// </summary>
    [HttpGet("incidents/{id:long}/evidence-pack/json")]
    [ProducesResponseType(200)]
    [ProducesResponseType(404)]
    public async Task<IActionResult> GetEvidencePackJson(long id)
    {
        try
        {
            var json = await _evidencePackGenerator.GenerateEvidencePackJsonAsync(id);
            return Content(json, "application/json");
        }
        catch (InvalidOperationException ex)
        {
            return NotFound(ex.Message);
        }
    }

    /// <summary>
    /// Get evidence pack PDF for an incident.
    /// </summary>
    [HttpGet("incidents/{id:long}/evidence-pack/pdf")]
    [ProducesResponseType(200)]
    [ProducesResponseType(404)]
    public async Task<IActionResult> GetEvidencePackPdf(long id)
    {
        try
        {
            var pdf = await _evidencePackGenerator.GenerateEvidencePackPdfAsync(id);
            return File(pdf, "application/pdf", $"evidence_pack_{id}.pdf");
        }
        catch (InvalidOperationException ex)
        {
            return NotFound(ex.Message);
        }
    }

    /// <summary>
    /// Generate regulator briefings for an incident.
    /// </summary>
    [HttpPost("incidents/{id:long}/regulator-briefings/generate")]
    [ProducesResponseType(typeof(List<RegulatorBriefingResult>), 200)]
    [ProducesResponseType(400)]
    public async Task<IActionResult> GenerateRegulatorBriefings(long id)
    {
        var results = await _briefingGenerator.GenerateAllBriefingsAsync(id);
        return Ok(results);
    }

    /// <summary>
    /// Get regulator briefings for an incident.
    /// </summary>
    [HttpGet("incidents/{id:long}/regulator-briefings")]
    [ProducesResponseType(200)]
    public async Task<IActionResult> GetRegulatorBriefings(long id)
    {
        var incident = await _signalProcessor.GetIncidentByIdAsync(id);
        if (incident == null)
        {
            return NotFound($"Incident {id} not found");
        }

        return Ok(incident.RegulatorBriefings);
    }

    /// <summary>
    /// Get regulator briefing PDF for a specific bank.
    /// </summary>
    [HttpGet("incidents/{id:long}/regulator-briefings/{bank}/pdf")]
    [ProducesResponseType(200)]
    [ProducesResponseType(404)]
    public async Task<IActionResult> GetRegulatorBriefingPdf(long id, string bank)
    {
        try
        {
            var pdf = await _briefingGenerator.GetBriefingPdfAsync(id, bank.ToUpperInvariant());
            return File(pdf, "application/pdf", $"regulator_briefing_{bank}_{id}.pdf");
        }
        catch (InvalidOperationException ex)
        {
            return NotFound(ex.Message);
        }
    }

    /// <summary>
    /// Get regulator briefing JSON for a specific bank.
    /// </summary>
    [HttpGet("incidents/{id:long}/regulator-briefings/{bank}/json")]
    [ProducesResponseType(200)]
    [ProducesResponseType(404)]
    public async Task<IActionResult> GetRegulatorBriefingJson(long id, string bank)
    {
        try
        {
            var json = await _briefingGenerator.GetBriefingJsonAsync(id, bank.ToUpperInvariant());
            return Content(json, "application/json");
        }
        catch (InvalidOperationException ex)
        {
            return NotFound(ex.Message);
        }
    }

    /// <summary>
    /// Get routing targets for a bank brand.
    /// </summary>
    [HttpGet("routing/targets")]
    [ProducesResponseType(typeof(RoutingTarget), 200)]
    public async Task<IActionResult> GetRoutingTargets([FromQuery] string? bankBrand, [FromQuery] string? koreId)
    {
        var bank = bankBrand ?? BankBrand.Other;

        if (!string.IsNullOrEmpty(koreId))
        {
            var incident = await _signalProcessor.GetIncidentByKoreIdAsync(koreId);
            if (incident != null)
            {
                bank = incident.BankBrand;
            }
        }

        var target = await _escalationRouter.GetRoutingTargetAsync(bank);
        return Ok(target);
    }

    /// <summary>
    /// Get submissions for an incident.
    /// </summary>
    [HttpGet("incidents/{id:long}/submissions")]
    [ProducesResponseType(200)]
    public async Task<IActionResult> GetSubmissions(long id)
    {
        var submissions = await _submissionService.GetSubmissionsAsync(id);
        return Ok(submissions);
    }

    /// <summary>
    /// Prepare submission kit for a specific bank.
    /// </summary>
    [HttpPost("incidents/{id:long}/submissions/{bank}/prepare")]
    [ProducesResponseType(typeof(SubmissionKitResult), 200)]
    [ProducesResponseType(400)]
    public async Task<IActionResult> PrepareSubmission(long id, string bank)
    {
        var result = await _submissionService.PrepareSubmissionKitAsync(id, bank.ToUpperInvariant());
        if (!result.Success)
        {
            return BadRequest(result);
        }

        return Ok(result);
    }

    /// <summary>
    /// Acknowledge submission for a specific bank (human gate).
    /// </summary>
    [HttpPost("incidents/{id:long}/submissions/{bank}/ack")]
    [Authorize(Roles = "Sentinel.Submit")]
    [ProducesResponseType(typeof(SubmissionKitResult), 200)]
    [ProducesResponseType(400)]
    public async Task<IActionResult> AcknowledgeSubmission(long id, string bank, [FromBody] AcknowledgeRequest request)
    {
        if (string.IsNullOrEmpty(request?.AcknowledgedBy))
        {
            return BadRequest("AcknowledgedBy is required");
        }

        var result = await _submissionService.AcknowledgeSubmissionAsync(id, bank.ToUpperInvariant(), request.AcknowledgedBy);
        if (!result.Success)
        {
            return BadRequest(result);
        }

        return Ok(result);
    }

    /// <summary>
    /// Submit to regulator for a specific bank.
    /// </summary>
    [HttpPost("incidents/{id:long}/submissions/{bank}/submit")]
    [Authorize(Roles = "Sentinel.Submit")]
    [ProducesResponseType(typeof(SubmissionKitResult), 200)]
    [ProducesResponseType(400)]
    public async Task<IActionResult> Submit(long id, string bank)
    {
        var result = await _submissionService.SubmitAsync(id, bank.ToUpperInvariant());
        if (!result.Success)
        {
            return BadRequest(result);
        }

        return Ok(result);
    }

    /// <summary>
    /// Get submission kit ZIP for a specific bank.
    /// </summary>
    [HttpGet("incidents/{id:long}/submissions/{bank}/kit")]
    [ProducesResponseType(200)]
    [ProducesResponseType(404)]
    public async Task<IActionResult> GetSubmissionKit(long id, string bank)
    {
        try
        {
            var zip = await _submissionService.GetSubmissionKitZipAsync(id, bank.ToUpperInvariant());
            return File(zip, "application/zip", $"submission_kit_{bank}_{id}.zip");
        }
        catch (InvalidOperationException ex)
        {
            return NotFound(ex.Message);
        }
    }

    /// <summary>
    /// Get draft email for a specific bank.
    /// </summary>
    [HttpGet("incidents/{id:long}/submissions/{bank}/draft-email")]
    [ProducesResponseType(200)]
    [ProducesResponseType(404)]
    public async Task<IActionResult> GetDraftEmail(long id, string bank)
    {
        try
        {
            var email = await _submissionService.GetDraftEmailAsync(id, bank.ToUpperInvariant());
            return Content(email, "message/rfc822");
        }
        catch (InvalidOperationException ex)
        {
            return NotFound(ex.Message);
        }
    }

    /// <summary>
    /// Get hash manifest for a specific bank.
    /// </summary>
    [HttpGet("incidents/{id:long}/submissions/{bank}/manifest")]
    [ProducesResponseType(typeof(HashManifest), 200)]
    [ProducesResponseType(404)]
    public async Task<IActionResult> GetHashManifest(long id, string bank)
    {
        try
        {
            var manifest = await _submissionService.GetHashManifestAsync(id, bank.ToUpperInvariant());
            return Ok(manifest);
        }
        catch (InvalidOperationException ex)
        {
            return NotFound(ex.Message);
        }
    }

    /// <summary>
    /// Get regulator target information for a bank.
    /// </summary>
    [HttpGet("regulators/{bank}")]
    [ProducesResponseType(typeof(RegulatorTarget), 200)]
    public async Task<IActionResult> GetRegulatorTarget(string bank)
    {
        var target = await _briefingGenerator.GetRegulatorTargetAsync(bank.ToUpperInvariant());
        return Ok(target);
    }

    /// <summary>
    /// Check if auto-submit is enabled.
    /// </summary>
    [HttpGet("config/auto-submit-enabled")]
    [ProducesResponseType(200)]
    public async Task<IActionResult> IsAutoSubmitEnabled()
    {
        var enabled = await _submissionService.IsAutoSubmitEnabledAsync();
        return Ok(new { enabled });
    }

    /// <summary>
    /// Health check endpoint.
    /// </summary>
    [HttpGet("health")]
    [AllowAnonymous]
    [ProducesResponseType(200)]
    public IActionResult Health()
    {
        return Ok(new
        {
            status = "healthy",
            service = "sentinel-inbound-nonposted",
            version = "7777.7.7",
            timestamp = DateTime.UtcNow
        });
    }
}

public class ResolveRequest
{
    public string ResolutionType { get; set; } = string.Empty;
    public string? Notes { get; set; }
}

public class EscalateRequest
{
    public string? TriggerReason { get; set; }
}

public class AcknowledgeRequest
{
    public string AcknowledgedBy { get; set; } = string.Empty;
}
