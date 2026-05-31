using global::Common.Fabric.GBCC;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace KoreNet.API.Controllers;

/// <summary>
/// GBCC Per-Bank Automation Controller — Per-bank compliance profiles, SLA enforcement,
/// routing decisions, and global GBCC rule application.
/// </summary>
[ApiController]
[Route("api/v1/gbcc/automation")]
[Authorize]
public class GBCCPerBankAutomationController : ControllerBase
{
    private readonly IGBCCPerBankAutomationService _automation;
    private readonly ILogger<GBCCPerBankAutomationController> _logger;

    public GBCCPerBankAutomationController(
        IGBCCPerBankAutomationService automation,
        ILogger<GBCCPerBankAutomationController> logger)
    {
        _automation = automation;
        _logger = logger;
    }
    /// <summary>Get the automation profile for a specific bank.</summary>
    [HttpGet("profile/{bankCode}")]
    public async Task<IActionResult> GetBankProfile(string bankCode, CancellationToken ct)
    {
        _logger.LogInformation("[GBCC-AUTOMATION] Get profile: {BankCode}", bankCode);
        try
        {
            var profile = await _automation.GetBankProfileAsync(bankCode, ct);
            return Ok(profile);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[GBCC-AUTOMATION] Get profile failed for {BankCode}", bankCode);
            return StatusCode(500, new { error = ex.Message });
        }
    }
    /// <summary>Get automation profiles for all tracked banks.</summary>
    [HttpGet("profiles/all")]
    public async Task<IActionResult> GetAllBankProfiles(CancellationToken ct)
    {
        var profiles = await _automation.GetAllBankProfilesAsync(ct);
        return Ok(profiles);
    }
    /// <summary>Execute the automation timeline for a bank/transaction pair.</summary>
    [HttpPost("timeline/execute")]
    public async Task<IActionResult> ExecuteAutomationTimeline([FromBody] AutomationTimelineRequest request, CancellationToken ct)
    {
        if (request == null || string.IsNullOrEmpty(request.BankCode) || string.IsNullOrEmpty(request.KoreId))
            return BadRequest(new { error = "bankCode and koreId are required" });

        var elapsed = TimeSpan.FromHours(request.ElapsedHours ?? 0);
        _logger.LogInformation("[GBCC-AUTOMATION] Execute timeline: bank={BankCode} koreId={KoreId} elapsed={Elapsed}", request.BankCode, request.KoreId, elapsed);
        try
        {
            var result = await _automation.ExecuteAutomationTimelineAsync(request.BankCode, request.KoreId, elapsed, ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[GBCC-AUTOMATION] Automation timeline failed");
            return StatusCode(500, new { error = ex.Message });
        }
    }
    /// <summary>Evaluate SLA breach status and trigger appropriate automation actions.</summary>
    [HttpPost("sla/evaluate")]
    public async Task<IActionResult> EvaluateSlaBreach([FromBody] SlaEvaluateRequest request, CancellationToken ct)
    {
        if (request == null || string.IsNullOrEmpty(request.BankCode) || string.IsNullOrEmpty(request.KoreId))
            return BadRequest(new { error = "bankCode and koreId are required" });

        var elapsed = TimeSpan.FromHours(request.ElapsedHours ?? 0);
        _logger.LogInformation("[GBCC-AUTOMATION] SLA evaluate: bank={BankCode} koreId={KoreId} posted={Posted}", request.BankCode, request.KoreId, request.IsPosted);
        try
        {
            var result = await _automation.EvaluateSlaBreach(request.BankCode, request.KoreId, request.IsPosted, request.IsVisible, elapsed, ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[GBCC-AUTOMATION] SLA evaluation failed");
            return StatusCode(500, new { error = ex.Message });
        }
    }
    /// <summary>Evaluate routing preference for a bank (SWIFT/DIRECT/EXIT).</summary>
    [HttpGet("routing/{bankCode}")]
    public async Task<IActionResult> EvaluateRouting(string bankCode, CancellationToken ct)
    {
        _logger.LogInformation("[GBCC-AUTOMATION] Evaluate routing: {BankCode}", bankCode);
        var decision = await _automation.EvaluateRoutingPreferenceAsync(bankCode, ct);
        return Ok(decision);
    }
    /// <summary>Check if a bank should be auto-downgraded from preferred routing.</summary>
    [HttpGet("routing/{bankCode}/auto-downgrade")]
    public async Task<IActionResult> ShouldAutoDowngrade(string bankCode, CancellationToken ct)
    {
        var shouldDowngrade = await _automation.ShouldAutoDowngradeRoutingAsync(bankCode, ct);
        return Ok(new { bankCode, shouldAutoDowngrade = shouldDowngrade, evaluatedAt = DateTime.UtcNow });
    }
    /// <summary>Check if auto-regulator-send is enabled for a bank.</summary>
    [HttpGet("regulator/{bankCode}/auto-send")]
    public async Task<IActionResult> ShouldEnableAutoRegulatorSend(string bankCode, CancellationToken ct)
    {
        var enabled = await _automation.ShouldEnableAutoRegulatorSendAsync(bankCode, ct);
        return Ok(new { bankCode, autoRegulatorSendEnabled = enabled, evaluatedAt = DateTime.UtcNow });
    }
    /// <summary>Apply all global GBCC rules for a bank/transaction pair.</summary>
    [HttpPost("rules/apply")]
    public async Task<IActionResult> ApplyGlobalRules([FromBody] GlobalRulesRequest request, CancellationToken ct)
    {
        if (request == null || string.IsNullOrEmpty(request.BankCode) || string.IsNullOrEmpty(request.KoreId))
            return BadRequest(new { error = "bankCode and koreId are required" });
        _logger.LogInformation("[GBCC-AUTOMATION] Apply global rules: bank={BankCode} koreId={KoreId}", request.BankCode, request.KoreId);
        try
        {
            var result = await _automation.ApplyGlobalRulesAsync(request.BankCode, request.KoreId, ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[GBCC-AUTOMATION] Global rules application failed");
            return StatusCode(500, new { error = ex.Message });
        }
    }
}

public class AutomationTimelineRequest
{
    public string BankCode { get; set; } = string.Empty;
    public string KoreId { get; set; } = string.Empty;
    public double? ElapsedHours { get; set; }
}

public class SlaEvaluateRequest
{
    public string BankCode { get; set; } = string.Empty;
    public string KoreId { get; set; } = string.Empty;
    public bool IsPosted { get; set; }
    public bool IsVisible { get; set; }
    public double? ElapsedHours { get; set; }
}

public class GlobalRulesRequest
{
    public string BankCode { get; set; } = string.Empty;
    public string KoreId { get; set; } = string.Empty;
}
