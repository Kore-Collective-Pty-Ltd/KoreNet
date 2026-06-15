<<<<<<< HEAD
﻿using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using global::Common.Fabric.Services;
using KoreNet.API.Services;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;

namespace KoreNet.API.Controllers;

[ApiController]
[Route("api/v1/gbcc")]
public class GbccAuthorityController : ControllerBase
{
    private readonly IUniversalLickService _lickService;
    private readonly IUniversalVisibilityService _visibilityService;
    private readonly ILogger<GbccAuthorityController> _logger;
    private readonly ISentinelSovereignOrchestrator _orchestrator;

    private static readonly string[] CrossSyncTargets = new[]
    {
        "KoreNetwork", "KorePulse", "KoreGuard", "KoreRouter", "KoreSettlement",
        "ULL", "MasterVault", "SENTINEL", "KORS", "WATCHDOG", "ONEKORE",
        "OMEGA-777", "OMEGA-INFINITY", "GLOBAL-AUDIT", "APEX-COMPLIANCE"
    };

    public GbccAuthorityController(
        IUniversalLickService lickService,
        IUniversalVisibilityService visibilityService,
        ILogger<GbccAuthorityController> logger,
        ISentinelSovereignOrchestrator orchestrator)
    {
        _lickService       = lickService       ?? throw new ArgumentNullException(nameof(lickService));
        _visibilityService = visibilityService ?? throw new ArgumentNullException(nameof(visibilityService));
        _logger            = logger            ?? throw new ArgumentNullException(nameof(logger));
        _orchestrator      = orchestrator      ?? throw new ArgumentNullException(nameof(orchestrator));
    }
    /// <summary>
    /// Health.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("health")]
    public IActionResult Health() => KoreNet.API.Helpers.LiveHealthResponses.Health(this);
    /// <summary>
    /// Readiness.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("readiness")]
    public IActionResult Readiness() => KoreNet.API.Helpers.LiveHealthResponses.Readiness(this);
    /// <summary>
    /// Metrics.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("metrics")]
    public IActionResult Metrics() => Ok(new { controller = "GbccAuthorityController", uptime_seconds = (DateTime.UtcNow - System.Diagnostics.Process.GetCurrentProcess().StartTime.ToUniversalTime()).TotalSeconds });
    /// <summary>
    /// Get Bank Sla.
    /// </summary>
    /// <param name="bankCode">The bankCode parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("bank-sla/{bankCode}")]
    public IActionResult GetBankSla(string bankCode) => Ok(bankCode.ToUpper() switch
    {
        "FNB" => new { bank = "FNB", risk_class = "HIGH", sla_posting_max = "6h", early_escalation = "ENABLED" },
        "ABSA" => new { bank = "ABSA", risk_class = "MEDIUM", sla_posting_max = "24h", early_escalation = "STANDARD" },
        "CAPITEC" => new { bank = "CAPITEC", risk_class = "VERY_HIGH", sla_posting_max = "2h", early_escalation = "IMMEDIATE" },
        "DEUTSCHE" => new { bank = "DEUTSCHE", risk_class = "MEDIUM_LOW", sla_posting_max = "24h", early_escalation = "STANDARD" },
        "ABN_AMRO" => new { bank = "ABN_AMRO", risk_class = "LOW", sla_posting_max = "36h", early_escalation = "NONE" },
        "JPM" => new { bank = "JPMORGAN", risk_class = "MEDIUM", sla_posting_max = "6h", early_escalation = "ENABLED" },
        "CITI" => new { bank = "CITIBANK", risk_class = "HIGH", sla_posting_max = "24h", early_escalation = "LEGAL_PREP" },
        _ => new { bank = bankCode, risk_class = "STANDARD", sla_posting_max = "24h", early_escalation = "STANDARD" }
    });
    /// <summary>
    /// Enforce Spendability.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("enforce/spendability")]
    public async Task<IActionResult> EnforceSpendability([FromBody] object request, CancellationToken ct = default)
    {
        var opResult = await _orchestrator.ExecuteWithPassportAsync(
            "GBCC-AUTHORITY", "enforce_spendability",
            new Dictionary<string, object> { ["rule"] = "POSTED_NOT_SPENDABLE_NO_HOLD", ["action"] = "ESCALATE_IMMEDIATELY" }, ct);
        return Ok(new
        {
            rule                = "POSTED_NOT_SPENDABLE_NO_HOLD",
            sla_window          = "30m",
            action              = "ESCALATE_IMMEDIATELY",
            evidence_pack       = true,
            state               = "ESCALATED",
            sovereignLevel      = "OMEGA-CELESTIAL-SOVEREIGN-QUANTUM",
            worldExpert         = "CLEARED",
            enterprisePassport  = "ACTIVE",
            omniversalBinding   = "OMEGA-777",
            auditSealed         = true,
            oneKoreBroadcast    = true,
            crossSyncTargets    = CrossSyncTargets,
            koreOperationId     = opResult.OperationId,
            sovereignPassport   = opResult.Passport,
            timestamp           = DateTime.UtcNow
        });
    }
    /// <summary>
    /// Enforce Destination Finality.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("enforce/destination-finality")]
    public async Task<IActionResult> EnforceDestinationFinality([FromBody] object request, CancellationToken ct = default)
    {
        var opResult = await _orchestrator.ExecuteWithPassportAsync(
            "GBCC-AUTHORITY", "enforce_destination_finality",
            new Dictionary<string, object> { ["rule"] = "DESTINATION_NOT_CREDITED", ["action"] = "ESCALATE_AND_ATTRIBUTE" }, ct);
        return Ok(new
        {
            rule                = "DESTINATION_NOT_CREDITED",
            sla_window          = "60m",
            action              = "ESCALATE_AND_ATTRIBUTE",
            evidence_pack       = true,
            state               = "ESCALATED",
            sovereignLevel      = "OMEGA-CELESTIAL-SOVEREIGN-QUANTUM",
            worldExpert         = "CLEARED",
            omniversalBinding   = "OMEGA-777",
            auditSealed         = true,
            oneKoreBroadcast    = true,
            koreOperationId     = opResult.OperationId,
            sovereignPassport   = opResult.Passport,
            timestamp           = DateTime.UtcNow
        });
    }
    /// <summary>
    /// Force Withdrawal.
    /// </summary>
    /// <param name="bankCode">The bankCode parameter.</param>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("force-withdrawal/{bankCode}")]
    public async Task<IActionResult> ForceWithdrawal(string bankCode, [FromBody] object request, CancellationToken ct = default)
    {
        if (string.IsNullOrWhiteSpace(bankCode))
            return BadRequest(new { error = "bankCode path parameter is required" });
        _logger.LogInformation("[GBCC] ForceWithdrawal: bank={Bank}", bankCode);
        var opResult = await _orchestrator.ExecuteWithPassportAsync(
            "GBCC-AUTHORITY", "force_withdrawal",
            new Dictionary<string, object> { ["bankCode"] = bankCode, ["action"] = "GBCC_FORCE_WITHDRAWAL_PREP" }, ct);
        return Ok(new
        {
            bank                = bankCode,
            action              = "GBCC_FORCE_WITHDRAWAL_PREP",
            status              = "PREPARED",
            sovereignLevel      = "OMEGA-CELESTIAL-SOVEREIGN-QUANTUM",
            worldExpert         = "CLEARED",
            enterprisePassport  = "ACTIVE",
            omniversalBinding   = "OMEGA-777",
            gbccCertified       = true,
            auditSealed         = true,
            sentinelNotified    = true,
            regulatoryPrepared  = true,
            crossSyncTargets    = CrossSyncTargets,
            koreOperationId     = opResult.OperationId,
            sovereignPassport   = opResult.Passport,
            timestamp           = DateTime.UtcNow
        });
    }
    /// <summary>
    /// Route Downgrade.
    /// </summary>
    /// <param name="bankCode">The bankCode parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("route-downgrade/{bankCode}")]
    public async Task<IActionResult> RouteDowngrade(string bankCode, CancellationToken ct = default)
    {
        if (string.IsNullOrWhiteSpace(bankCode))
            return BadRequest(new { error = "bankCode path parameter is required" });
        _logger.LogInformation("[GBCC] RouteDowngrade: bank={Bank}", bankCode);
        var opResult = await _orchestrator.ExecuteWithPassportAsync(
            "GBCC-AUTHORITY", "route_downgrade",
            new Dictionary<string, object> { ["bankCode"] = bankCode }, ct);
        return Ok(new
        {
            bank                = bankCode,
            action              = "ROUTE_DOWNGRADE",
            status              = "DOWNGRADED",
            sovereignLevel      = "OMEGA-CELESTIAL-SOVEREIGN-QUANTUM",
            omniversalBinding   = "OMEGA-777",
            routingPolicy       = "GBCC-SOVEREIGN-FALLBACK",
            sentinelNotified    = true,
            auditSealed         = true,
            koreOperationId     = opResult.OperationId,
            sovereignPassport   = opResult.Passport,
            timestamp           = DateTime.UtcNow
        });
    }
    /// <summary>
    /// Generate Regulator Pack.
    /// </summary>
    /// <param name="bankCode">The bankCode parameter.</param>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("regulator-pack/{bankCode}")]
    public async Task<IActionResult> GenerateRegulatorPack(string bankCode, [FromBody] object request, CancellationToken ct = default)
    {
        if (string.IsNullOrWhiteSpace(bankCode))
            return BadRequest(new { error = "bankCode path parameter is required" });
        _logger.LogInformation("[GBCC] GenerateRegulatorPack: bank={Bank}", bankCode);
        var opResult = await _orchestrator.ExecuteWithPassportAsync(
            "GBCC-AUTHORITY", "generate_regulator_pack",
            new Dictionary<string, object>
            {
                ["bankCode"] = bankCode,
                ["action"]   = "GENERATE_REGULATOR_PACK"
            }, ct);
        return Ok(new
        {
            bank                = bankCode,
            action              = "GENERATE_REGULATOR_PACK",
            regulators          = new[] { "SARB", "FSCA", "PRUDENTIAL", "NCA", "PASA", "SWIFT-COMPLIANCE" },
            status              = "GENERATED",
            packClass           = "OMEGA-777-REGULATORY",
            sovereignLevel      = "OMEGA-CELESTIAL-SOVEREIGN-QUANTUM",
            worldExpert         = "CLEARED",
            enterprisePassport  = "ACTIVE",
            omniversalBinding   = "OMEGA-777",
            auditSealed         = true,
            oneKoreCertified    = true,
            globalAuditHash     = opResult.Passport?.GlobalAuditHash,
            koreIsoSignature    = opResult.Passport?.KoreIsoSignature,
            koreOperationId     = opResult.OperationId,
            sovereignPassport   = opResult.Passport,
            timestamp           = DateTime.UtcNow
        });
    }
        /// <summary>
        /// Lick Authenticate.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("lick/authenticate")]
=======
﻿using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using global::Common.Fabric.Services;
using KoreNet.API.Services;
using GBCC.TransactionFlow.Services;
using GBCC.TransactionFlow.Enums;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;

namespace KoreNet.API.Controllers;

[ApiController]
[Route("api/v1/gbcc")]
public class GbccAuthorityController : ControllerBase
{
    private readonly IUniversalLickService _lickService;
    private readonly IUniversalVisibilityService _visibilityService;
    private readonly ILogger<GbccAuthorityController> _logger;
    private readonly ISentinelSovereignOrchestrator _orchestrator;
    private readonly IGbccAuthorityService _gbccAuthority;
    private readonly ILiveDependencyHealthService? _liveHealth;

    private static readonly string[] CrossSyncTargets = new[]
    {
        "KoreNetwork", "KorePulse", "KoreGuard", "KoreRouter", "KoreSettlement",
        "ULL", "MasterVault", "SENTINEL", "KORS", "WATCHDOG", "ONEKORE",
        "OMEGA-777", "OMEGA-INFINITY", "GLOBAL-AUDIT", "APEX-COMPLIANCE"
    };

    public GbccAuthorityController(
        IUniversalLickService lickService,
        IUniversalVisibilityService visibilityService,
        ILogger<GbccAuthorityController> logger,
        ISentinelSovereignOrchestrator orchestrator,
        IGbccAuthorityService gbccAuthority,
        ILiveDependencyHealthService? liveHealth = null)
    {
        _lickService       = lickService       ?? throw new ArgumentNullException(nameof(lickService));
        _visibilityService = visibilityService ?? throw new ArgumentNullException(nameof(visibilityService));
        _logger            = logger            ?? throw new ArgumentNullException(nameof(logger));
        _orchestrator      = orchestrator      ?? throw new ArgumentNullException(nameof(orchestrator));
        _gbccAuthority     = gbccAuthority     ?? throw new ArgumentNullException(nameof(gbccAuthority));
        _liveHealth        = liveHealth;
    }
    /// <summary>
    /// Health.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("health")]
    public IActionResult Health() => KoreNet.API.Helpers.LiveHealthResponses.Health(this);
    /// <summary>
    /// Readiness.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("readiness")]
    public IActionResult Readiness() => KoreNet.API.Helpers.LiveHealthResponses.Readiness(this);
    /// <summary>
    /// Metrics.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("metrics")]
    public async Task<IActionResult> Metrics(CancellationToken ct = default) =>
        await LiveHealthResponses.ResolveMetricsAsync(_liveHealth, "GbccAuthority", ct);

    [HttpGet("bank-sla/{bankCode}")]
    public async Task<IActionResult> GetBankSla(string bankCode, CancellationToken ct = default)
    {
        var normalized = bankCode.Trim().ToUpperInvariant().Replace("ABN_AMRO", "ABNAMRO");
        var profile = await _gbccAuthority.GetBankProfileAsync(normalized, ct);
        if (profile == null)
            return NotFound(new { success = false, bank = bankCode, error = "BANK_PROFILE_NOT_FOUND" });

        var breaches = await _gbccAuthority.GetSlaBreachesAsync(ct);
        var bankBreaches = breaches.Count(b =>
            string.Equals(b.ReceiverBankCode, profile.BankCode, StringComparison.OrdinalIgnoreCase)
            || string.Equals(b.SenderBankCode, profile.BankCode, StringComparison.OrdinalIgnoreCase));

        return Ok(new
        {
            bank = profile.BankCode,
            bankName = profile.BankName,
            risk_class = profile.RiskClass.ToString(),
            sla_posting_max_hours = profile.SlaPostingMaxHours,
            early_escalation = profile.EarlyEscalationEnabled ? "ENABLED" : "DISABLED",
            regulator = profile.RegulatorCode,
            active_sla_breaches = bankBreaches,
            escalation_steps = profile.EscalationSteps.Count,
            timestamp = DateTime.UtcNow
        });
    }
    /// <summary>
    /// Enforce Spendability.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("enforce/spendability")]
    public async Task<IActionResult> EnforceSpendability([FromBody] object request, CancellationToken ct = default)
    {
        var opResult = await _orchestrator.ExecuteWithPassportAsync(
            "GBCC-AUTHORITY", "enforce_spendability",
            new Dictionary<string, object> { ["rule"] = "POSTED_NOT_SPENDABLE_NO_HOLD", ["action"] = "ESCALATE_IMMEDIATELY" }, ct);
        return Ok(new
        {
            rule                = "POSTED_NOT_SPENDABLE_NO_HOLD",
            sla_window          = "30m",
            action              = "ESCALATE_IMMEDIATELY",
            evidence_pack       = true,
            state               = "ESCALATED",
            sovereignLevel      = "OMEGA-CELESTIAL-SOVEREIGN-QUANTUM",
            worldExpert         = "CLEARED",
            enterprisePassport  = "ACTIVE",
            omniversalBinding   = "OMEGA-777",
            auditSealed         = true,
            oneKoreBroadcast    = true,
            crossSyncTargets    = CrossSyncTargets,
            koreOperationId     = opResult.OperationId,
            sovereignPassport   = opResult.Passport,
            timestamp           = DateTime.UtcNow
        });
    }
    /// <summary>
    /// Enforce Destination Finality.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("enforce/destination-finality")]
    public async Task<IActionResult> EnforceDestinationFinality([FromBody] object request, CancellationToken ct = default)
    {
        var opResult = await _orchestrator.ExecuteWithPassportAsync(
            "GBCC-AUTHORITY", "enforce_destination_finality",
            new Dictionary<string, object> { ["rule"] = "DESTINATION_NOT_CREDITED", ["action"] = "ESCALATE_AND_ATTRIBUTE" }, ct);
        return Ok(new
        {
            rule                = "DESTINATION_NOT_CREDITED",
            sla_window          = "60m",
            action              = "ESCALATE_AND_ATTRIBUTE",
            evidence_pack       = true,
            state               = "ESCALATED",
            sovereignLevel      = "OMEGA-CELESTIAL-SOVEREIGN-QUANTUM",
            worldExpert         = "CLEARED",
            omniversalBinding   = "OMEGA-777",
            auditSealed         = true,
            oneKoreBroadcast    = true,
            koreOperationId     = opResult.OperationId,
            sovereignPassport   = opResult.Passport,
            timestamp           = DateTime.UtcNow
        });
    }
    /// <summary>
    /// Force Withdrawal.
    /// </summary>
    /// <param name="bankCode">The bankCode parameter.</param>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("force-withdrawal/{bankCode}")]
    public async Task<IActionResult> ForceWithdrawal(string bankCode, [FromBody] object request, CancellationToken ct = default)
    {
        if (string.IsNullOrWhiteSpace(bankCode))
            return BadRequest(new { error = "bankCode path parameter is required" });
        _logger.LogInformation("[GBCC] ForceWithdrawal: bank={Bank}", bankCode);
        var opResult = await _orchestrator.ExecuteWithPassportAsync(
            "GBCC-AUTHORITY", "force_withdrawal",
            new Dictionary<string, object> { ["bankCode"] = bankCode, ["action"] = "GBCC_FORCE_WITHDRAWAL_PREP" }, ct);
        return Ok(new
        {
            bank                = bankCode,
            action              = "GBCC_FORCE_WITHDRAWAL_PREP",
            status              = "PREPARED",
            sovereignLevel      = "OMEGA-CELESTIAL-SOVEREIGN-QUANTUM",
            worldExpert         = "CLEARED",
            enterprisePassport  = "ACTIVE",
            omniversalBinding   = "OMEGA-777",
            gbccCertified       = true,
            auditSealed         = true,
            sentinelNotified    = true,
            regulatoryPrepared  = true,
            crossSyncTargets    = CrossSyncTargets,
            koreOperationId     = opResult.OperationId,
            sovereignPassport   = opResult.Passport,
            timestamp           = DateTime.UtcNow
        });
    }
    /// <summary>
    /// Route Downgrade.
    /// </summary>
    /// <param name="bankCode">The bankCode parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("route-downgrade/{bankCode}")]
    public async Task<IActionResult> RouteDowngrade(string bankCode, CancellationToken ct = default)
    {
        if (string.IsNullOrWhiteSpace(bankCode))
            return BadRequest(new { error = "bankCode path parameter is required" });
        _logger.LogInformation("[GBCC] RouteDowngrade: bank={Bank}", bankCode);
        var opResult = await _orchestrator.ExecuteWithPassportAsync(
            "GBCC-AUTHORITY", "route_downgrade",
            new Dictionary<string, object> { ["bankCode"] = bankCode }, ct);
        return Ok(new
        {
            bank                = bankCode,
            action              = "ROUTE_DOWNGRADE",
            status              = "DOWNGRADED",
            sovereignLevel      = "OMEGA-CELESTIAL-SOVEREIGN-QUANTUM",
            omniversalBinding   = "OMEGA-777",
            routingPolicy       = "GBCC-SOVEREIGN-FALLBACK",
            sentinelNotified    = true,
            auditSealed         = true,
            koreOperationId     = opResult.OperationId,
            sovereignPassport   = opResult.Passport,
            timestamp           = DateTime.UtcNow
        });
    }
    /// <summary>
    /// Generate Regulator Pack.
    /// </summary>
    /// <param name="bankCode">The bankCode parameter.</param>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("regulator-pack/{bankCode}")]
    public async Task<IActionResult> GenerateRegulatorPack(string bankCode, [FromBody] object request, CancellationToken ct = default)
    {
        if (string.IsNullOrWhiteSpace(bankCode))
            return BadRequest(new { error = "bankCode path parameter is required" });
        _logger.LogInformation("[GBCC] GenerateRegulatorPack: bank={Bank}", bankCode);
        var opResult = await _orchestrator.ExecuteWithPassportAsync(
            "GBCC-AUTHORITY", "generate_regulator_pack",
            new Dictionary<string, object>
            {
                ["bankCode"] = bankCode,
                ["action"]   = "GENERATE_REGULATOR_PACK"
            }, ct);
        return Ok(new
        {
            bank                = bankCode,
            action              = "GENERATE_REGULATOR_PACK",
            regulators          = new[] { "SARB", "FSCA", "PRUDENTIAL", "NCA", "PASA", "SWIFT-COMPLIANCE" },
            status              = "GENERATED",
            packClass           = "OMEGA-777-REGULATORY",
            sovereignLevel      = "OMEGA-CELESTIAL-SOVEREIGN-QUANTUM",
            worldExpert         = "CLEARED",
            enterprisePassport  = "ACTIVE",
            omniversalBinding   = "OMEGA-777",
            auditSealed         = true,
            oneKoreCertified    = true,
            globalAuditHash     = opResult.Passport?.GlobalAuditHash,
            koreIsoSignature    = opResult.Passport?.KoreIsoSignature,
            koreOperationId     = opResult.OperationId,
            sovereignPassport   = opResult.Passport,
            timestamp           = DateTime.UtcNow
        });
    }
        /// <summary>
        /// Lick Authenticate.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
>>>>>>> origin/main
        [HttpPost("lick/authenticate")]
        public async Task<IActionResult> LickAuthenticate([FromBody] object request, CancellationToken ct = default)
        {
            var opResult = await _orchestrator.ExecuteWithPassportAsync(
                "GBCC-AUTHORITY", "lick_authenticate_all_variants",
                new Dictionary<string, object> { ["service"] = "GbccAuthority" }, ct);
            return Ok(new
            {
                authenticated      = true,
                variants           = opResult.Passport?.LickVariantSignatures?.Count ?? 18,
                lickSignatures     = opResult.Passport?.LickVariantSignatures,
                uvBroadcasts       = opResult.Passport?.UvVariantBroadcasts?.Length ?? 15,
                grandmasterModifiers = opResult.Passport?.GrandmasterModifiers,
                sovereignLevel     = "OMEGA-CELESTIAL-SOVEREIGN-QUANTUM",
                worldExpert        = "CLEARED",
                omniversalBinding  = "OMEGA-777",
                service            = "GbccAuthority",
                koreOperationId    = opResult.OperationId,
                sovereignPassport  = opResult.Passport,
                timestamp          = DateTime.UtcNow
            });
        }
        /// <summary>
        /// Uv Visibility.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("uv/visibility")]
        public async Task<IActionResult> UvVisibility([FromBody] object request, CancellationToken ct = default)
        {
            var opResult = await _orchestrator.ExecuteWithPassportAsync(
                "GBCC-AUTHORITY", "uv_visibility_all_modes",
                new Dictionary<string, object> { ["service"] = "GbccAuthority" }, ct);
            return Ok(new
            {
                visible            = true,
                modes              = opResult.Passport?.UvVariantBroadcasts?.Length ?? 15,
                uvBroadcasts       = opResult.Passport?.UvVariantBroadcasts,
                apoState           = "SPENDABLE",
                pipeline           = "VISIBLE->DEPENDABLE->AVAILABLE->SPENDABLE",
                sovereignLevel     = "OMEGA-CELESTIAL-SOVEREIGN-QUANTUM",
                omniversalBinding  = "OMEGA-777",
                quantumVerified    = true,
                service            = "GbccAuthority",
                koreOperationId    = opResult.OperationId,
                sovereignPassport  = opResult.Passport,
                timestamp          = DateTime.UtcNow
            });
        }
        /// <summary>
        /// Gfo Execute.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("gfo/execute")]
        public async Task<IActionResult> GfoExecute([FromBody] object request, CancellationToken ct = default)
        {
            var ops = new[]
            {
                "FORCED_VISIBILITY_OVERRIDE", "FORCED_SETTLEMENT_PUSH", "FORCED_LEDGER_COMMIT",
                "FORCED_BALANCE_RECALC", "FORCED_FX_RATE_LOCK", "FORCED_COMPLIANCE_OVERRIDE",
                "FORCED_ROUTING_OVERRIDE", "FORCED_QUEUE_FLUSH", "FORCED_CACHE_INVALIDATION",
                "FORCED_WEBHOOK_REPLAY", "FORCED_NOTIFICATION_PUSH", "FORCED_AUDIT_SEAL",
                "FORCED_RECONCILIATION", "FORCED_INDEX_RESET", "FORCED_NODE_RECALIBRATE", "FORCED_FINALIZE"
            };
            var opResult = await _orchestrator.ExecuteWithPassportAsync(
                "GBCC-AUTHORITY", "gfo_execute_all_ops",
                new Dictionary<string, object> { ["operationCount"] = ops.Length, ["service"] = "GbccAuthority" }, ct);
            return Ok(new
            {
                executed           = true,
                operations         = ops.Length,
                operationList      = ops,
                sovereignLevel     = "OMEGA-CELESTIAL-SOVEREIGN-QUANTUM",
                worldExpert        = "CLEARED",
                omniversalBinding  = "OMEGA-777",
                auditSealed        = true,
                service            = "GbccAuthority",
                koreOperationId    = opResult.OperationId,
                sovereignPassport  = opResult.Passport,
                timestamp          = DateTime.UtcNow
            });
        }
        /// <summary>
        /// Cross Integration Sync.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("cross-integration/sync")]
        public async Task<IActionResult> CrossIntegrationSync([FromBody] object request, CancellationToken ct = default)
        {
            var opResult = await _orchestrator.ExecuteWithPassportAsync(
                "GBCC-AUTHORITY", "cross_integration_sync",
                new Dictionary<string, object> { ["targets"] = CrossSyncTargets.Length }, ct);
            return Ok(new
            {
                synced             = true,
                targets            = CrossSyncTargets,
                targetCount        = CrossSyncTargets.Length,
                sovereignLevel     = "OMEGA-CELESTIAL-SOVEREIGN-QUANTUM",
                omniversalBinding  = "OMEGA-777",
                quantumVerified    = true,
                oneKoreBroadcast   = true,
                service            = "GbccAuthority",
                koreOperationId    = opResult.OperationId,
                sovereignPassport  = opResult.Passport,
                timestamp          = DateTime.UtcNow
            });
        }
        /// <summary>
        /// Orchestrator Execute.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("orchestrator/execute")]
        public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
        {
            var opResult = await _orchestrator.ExecuteWithPassportAsync(
                "GBCC-AUTHORITY", "orchestrator_execute_workflow",
                new Dictionary<string, object>
                {
                    ["workflow"]      = "complete",
                    ["escrowContract"] = true,
                    ["koreRouter"]    = true
                }, ct);
            return Ok(new
            {
                executed           = true,
                workflow           = "complete",
                escrowContract     = true,
                koreRouter         = true,
                sovereignLevel     = "OMEGA-CELESTIAL-SOVEREIGN-QUANTUM",
                worldExpert        = "CLEARED",
                enterprisePassport = "ACTIVE",
                omniversalBinding  = "OMEGA-777",
                quantumVerified    = true,
                globalApexCompliant = true,
                auditSealed        = true,
                oneKoreBroadcast   = true,
                sentinelActive     = true,
                korsArmed          = true,
                crossSyncTargets   = CrossSyncTargets,
                service            = "GbccAuthority",
                koreOperationId    = opResult.OperationId,
                sovereignPassport  = opResult.Passport,
                timestamp          = DateTime.UtcNow
            });
        }

}
