using KoreNet.API.Models.BankOnboarding;
using KoreNet.API.Services.BankOnboarding;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace BankOnboarding.Module.Controllers;

/// <summary>
/// HTTP surface over the real bank-onboarding services (source-linked from KoreNet.API).
/// Every mutation requires authorization and is attributed to the caller identity.
/// </summary>
[ApiController]
[Route("api/bank-onboarding")]
[Authorize]
public sealed class BankOnboardingController : ControllerBase
{
    private readonly IBankApplicationValidationService _validation;
    private readonly IBankOnboardingOrchestrationService _orchestration;
    private readonly IBankOnboardingMonitoringService _monitoring;
    private readonly IBankOnboardingLickService _lick;
    private readonly IBankOnboardingCrossIntegrationService _crossIntegration;
    private readonly IUniversalVerificationService _verification;
    private readonly ISecureDocumentUploadService _documents;
    private readonly IOnboardingTelemetryService _telemetry;

    public BankOnboardingController(
        IBankApplicationValidationService validation,
        IBankOnboardingOrchestrationService orchestration,
        IBankOnboardingMonitoringService monitoring,
        IBankOnboardingLickService lick,
        IBankOnboardingCrossIntegrationService crossIntegration,
        IUniversalVerificationService verification,
        ISecureDocumentUploadService documents,
        IOnboardingTelemetryService telemetry)
    {
        _validation = validation;
        _orchestration = orchestration;
        _monitoring = monitoring;
        _lick = lick;
        _crossIntegration = crossIntegration;
        _verification = verification;
        _documents = documents;
        _telemetry = telemetry;
    }

    private string Actor => User?.Identity?.Name ?? "unknown";
    private string SubmitterIp => HttpContext.Connection.RemoteIpAddress?.ToString() ?? "unknown";

    // ---------- Validation ----------

    [HttpPost("validate")]
    public async Task<IActionResult> Validate([FromBody] BankOnboardingRequest request) =>
        Ok(await _validation.ValidateApplicationAsync(request, SubmitterIp));

    // ---------- Orchestration ----------

    [HttpPost("{applicationId}/workflow/initiate")]
    public async Task<IActionResult> InitiateWorkflow(string applicationId) =>
        Ok(await _orchestration.InitiateWorkflowAsync(applicationId, Actor));

    [HttpGet("{applicationId}/workflow")]
    public async Task<IActionResult> WorkflowStatus(string applicationId) =>
        Ok(await _orchestration.GetWorkflowStatusAsync(applicationId));

    [HttpPost("{applicationId}/workflow/{workflowId}/advance")]
    public async Task<IActionResult> AdvanceWorkflow(string applicationId, string workflowId) =>
        Ok(await _orchestration.AdvanceWorkflowAsync(applicationId, workflowId));

    [HttpPost("{applicationId}/workflow/{workflowId}/step/{stepName}")]
    public async Task<IActionResult> ExecuteStep(string applicationId, string workflowId, string stepName) =>
        Ok(await _orchestration.ExecuteStepAsync(applicationId, workflowId, stepName));

    [HttpGet("{applicationId}/workflow/{workflowId}/steps")]
    public async Task<IActionResult> WorkflowSteps(string applicationId, string workflowId) =>
        Ok(await _orchestration.GetWorkflowStepsAsync(applicationId, workflowId));

    // ---------- Universal Verification ----------

    [HttpPost("{applicationId}/uv/run-all")]
    public async Task<IActionResult> RunAllUv(string applicationId, [FromBody] BankOnboardingRequest request) =>
        Ok(await _verification.RunAllUvChecksAsync(applicationId, request, SubmitterIp));

    [HttpPost("{applicationId}/uv/{uvVariant}")]
    public async Task<IActionResult> RunSingleUv(string applicationId, string uvVariant, [FromBody] BankOnboardingRequest request) =>
        Ok(await _verification.RunSingleUvCheckAsync(applicationId, uvVariant, request, SubmitterIp));

    [HttpGet("{applicationId}/uv")]
    public async Task<IActionResult> UvResults(string applicationId) =>
        Ok(await _verification.GetUvResultsAsync(applicationId));

    [HttpGet("{applicationId}/uv/compliance")]
    public async Task<IActionResult> UvCompliance(string applicationId) =>
        Ok(await _verification.GetComplianceSummaryAsync(applicationId));

    // ---------- LICK signatures ----------

    [HttpPost("{applicationId}/lick/sign")]
    public async Task<IActionResult> GenerateSignature(
        string applicationId, [FromQuery] string lickVariant, [FromBody] string data) =>
        Ok(await _lick.GenerateSignatureAsync(applicationId, lickVariant, data, Actor));

    [HttpPost("{applicationId}/lick/verify")]
    public async Task<IActionResult> VerifySignature(
        string applicationId, [FromQuery] string signature, [FromQuery] string lickVariant) =>
        Ok(await _lick.VerifySignatureAsync(applicationId, signature, lickVariant, Actor));

    [HttpPost("{applicationId}/lick/sign-batch")]
    public async Task<IActionResult> GenerateBatchSignatures(
        string applicationId, [FromQuery] string[] lickVariants, [FromBody] string data) =>
        Ok(await _lick.GenerateBatchSignaturesAsync(applicationId, lickVariants, data, Actor));

    [HttpPost("{applicationId}/lick/verify-all")]
    public async Task<IActionResult> VerifyAllVariants(string applicationId) =>
        Ok(await _lick.VerifyAllVariantsAsync(applicationId, Actor));

    [HttpGet("{applicationId}/lick/signatures")]
    public async Task<IActionResult> Signatures(string applicationId) =>
        Ok(await _lick.GetSignaturesAsync(applicationId));

    [HttpPost("lick/{signatureId:long}/revoke")]
    public async Task<IActionResult> RevokeSignature(long signatureId, [FromQuery] string reason)
    {
        await _lick.RevokeSignatureAsync(signatureId, reason);
        return Ok(new { revoked = signatureId, reason });
    }

    // ---------- Cross-integration ----------

    [HttpPost("{applicationId}/cross-integration/run")]
    public async Task<IActionResult> RunCrossIntegration(string applicationId) =>
        Ok(await _crossIntegration.RunFullCrossIntegrationAsync(applicationId));

    [HttpGet("{applicationId}/cross-integration/events")]
    public async Task<IActionResult> IntegrationEvents(string applicationId) =>
        Ok(await _crossIntegration.GetIntegrationEventsAsync(applicationId));

    // ---------- Documents ----------

    [HttpGet("documents/{documentId}/signed-url")]
    public async Task<IActionResult> SignedUrl(string documentId, [FromQuery] int expiryMinutes = 15) =>
        Ok(new { url = await _documents.GenerateSignedUrlAsync(documentId, expiryMinutes) });

    // ---------- Monitoring / telemetry ----------

    [HttpGet("monitoring/dashboard")]
    public async Task<IActionResult> Dashboard() => Ok(await _monitoring.GetDashboardMetricsAsync());

    [HttpGet("monitoring/alerts")]
    public async Task<IActionResult> Alerts() => Ok(await _monitoring.GetActiveAlertsAsync());

    [HttpGet("monitoring/pipeline")]
    public async Task<IActionResult> Pipeline() => Ok(await _monitoring.GetPipelineHealthAsync());

    [HttpGet("{applicationId}/monitoring")]
    public async Task<IActionResult> ApplicationMetrics(string applicationId) =>
        Ok(await _monitoring.GetApplicationMetricsAsync(applicationId));

    [HttpPost("{applicationId}/monitoring/validation-gate")]
    public async Task<IActionResult> ValidationGate(string applicationId) =>
        Ok(await _monitoring.RunValidationGateAsync(applicationId));

    [HttpGet("telemetry")]
    public async Task<IActionResult> Telemetry() => Ok(await _telemetry.GetMetricsAsync());
}
