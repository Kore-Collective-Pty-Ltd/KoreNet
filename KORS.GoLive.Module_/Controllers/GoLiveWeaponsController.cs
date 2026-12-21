using KORS.GoLive.Module.Services;
using KoreNet.Messaging.Abstractions;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace KORS.GoLive.Module.Controllers;

/// <summary>
/// KORS Go-Live Weapons Controller.
/// Exposes the full arsenal of KORS Go-Live integration services as direct HTTP weapon endpoints.
/// Sections: UETR SEARCH WEAPONS, LICK WEAPONS, UV WEAPONS, CROSS-VALIDATION WEAPONS,
///           SERVICE BUS WEAPONS, GRAPH API WEAPONS, PIPELINE OVERRIDE WEAPONS.
/// </summary>
[ApiController]
[Authorize]
public class GoLiveWeaponsController : ControllerBase
{
    private readonly ILogger<GoLiveWeaponsController> _logger;
    private readonly IKORSUetrSearchService _uetrSearch;
    private readonly IGoLiveLickIntegrationService _lick;
    private readonly IGoLiveUvIntegrationService _uv;
    private readonly IGoLiveCrossValidationService _crossValidation;
    private readonly IGoLiveServiceBusIntegrationService _serviceBus;
    private readonly IGoLiveGraphApiIntegrationService _graphApi;

    public GoLiveWeaponsController(
        ILogger<GoLiveWeaponsController> logger,
        IKORSUetrSearchService uetrSearch,
        IGoLiveLickIntegrationService lick,
        IGoLiveUvIntegrationService uv,
        IGoLiveCrossValidationService crossValidation,
        IGoLiveServiceBusIntegrationService serviceBus,
        IGoLiveGraphApiIntegrationService graphApi)
    {
        _logger = logger;
        _uetrSearch = uetrSearch;
        _lick = lick;
        _uv = uv;
        _crossValidation = crossValidation;
        _serviceBus = serviceBus;
        _graphApi = graphApi;
    }

    // ══════════════════════════════════════════════════════════
    // UETR SEARCH WEAPONS
    // ══════════════════════════════════════════════════════════

    /// <summary>KORS UETR Search — locate a transaction by UETR across all connected systems.</summary>
    [HttpGet("api/v1/kors/uetr/{uetr}")]
    public async Task<IActionResult> SearchByUetr(string uetr, CancellationToken ct)
    {
        if (string.IsNullOrWhiteSpace(uetr))
            return BadRequest(new { error = "uetr is required" });
        _logger.LogInformation("[KORS-WEAPONS] UETR search: {Uetr}", uetr);
        try
        {
            var result = await _uetrSearch.SearchByUetrAsync(uetr, ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[KORS-WEAPONS] UETR search failed for {Uetr}", uetr);
            return StatusCode(500, new { error = ex.Message, uetr });
        }
    }

    /// <summary>KORS KoreId Search — locate a transaction by KoreId across all connected systems.</summary>
    [HttpGet("api/v1/kors/koreid/{koreId}")]
    public async Task<IActionResult> SearchByKoreId(string koreId, CancellationToken ct)
    {
        if (string.IsNullOrWhiteSpace(koreId))
            return BadRequest(new { error = "koreId is required" });
        _logger.LogInformation("[KORS-WEAPONS] KoreId search: {KoreId}", koreId);
        try
        {
            var result = await _uetrSearch.SearchByKoreIdAsync(koreId, ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[KORS-WEAPONS] KoreId search failed for {KoreId}", koreId);
            return StatusCode(500, new { error = ex.Message, koreId });
        }
    }

    /// <summary>KORS Batch UETR Search — search multiple UETRs in one call.</summary>
    [HttpPost("api/v1/kors/uetr/batch")]
    public async Task<IActionResult> BatchSearchUetr([FromBody] UetrBatchRequest request, CancellationToken ct)
    {
        if (request?.Uetrs == null || request.Uetrs.Length == 0)
            return BadRequest(new { error = "uetrs array is required" });
        _logger.LogInformation("[KORS-WEAPONS] Batch UETR search: {Count} UETRs", request.Uetrs.Length);
        try
        {
            var results = await _uetrSearch.BatchSearchByUetrAsync(request.Uetrs, ct);
            return Ok(results);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[KORS-WEAPONS] Batch UETR search failed");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>Get UETR Sync Status across all rail adapters.</summary>
    [HttpGet("api/v1/kors/sync/uetr")]
    public async Task<IActionResult> GetUetrSyncStatus(CancellationToken ct)
    {
        var status = await _uetrSearch.GetUetrSyncStatusAsync(ct);
        return Ok(status);
    }

    /// <summary>Get UV Sync Status for the KORS pipeline.</summary>
    [HttpGet("api/v1/kors/sync/uv")]
    public async Task<IActionResult> GetUvSyncStatus(CancellationToken ct)
    {
        var status = await _uetrSearch.GetUvSyncStatusAsync(ct);
        return Ok(status);
    }

    /// <summary>Get Rail Sync Status.</summary>
    [HttpGet("api/v1/kors/sync/rail")]
    public async Task<IActionResult> GetRailSyncStatus(CancellationToken ct)
    {
        var status = await _uetrSearch.GetRailSyncStatusAsync(ct);
        return Ok(status);
    }

    /// <summary>Get Ledger Sync Status.</summary>
    [HttpGet("api/v1/kors/sync/ledger")]
    public async Task<IActionResult> GetLedgerSyncStatus(CancellationToken ct)
    {
        var status = await _uetrSearch.GetLedgerSyncStatusAsync(ct);
        return Ok(status);
    }

    /// <summary>Validate Topology Sync — cross-check all nodes are in consensus.</summary>
    [HttpPost("api/v1/kors/sync/topology/validate")]
    public async Task<IActionResult> ValidateTopologySync(CancellationToken ct)
    {
        _logger.LogInformation("[KORS-WEAPONS] Topology sync validation triggered");
        var result = await _uetrSearch.ValidateTopologySyncAsync(ct);
        return Ok(result);
    }

    // ══════════════════════════════════════════════════════════
    // LICK WEAPONS
    // ══════════════════════════════════════════════════════════

    /// <summary>Sign a Go-Live section result with LICK.</summary>
    [HttpPost("api/v1/kors/lick/sign")]
    public async Task<IActionResult> LickSign([FromBody] LickSignRequest request, CancellationToken ct)
    {
        if (request == null || request.SectionNumber <= 0 || string.IsNullOrEmpty(request.Payload))
            return BadRequest(new { error = "sectionNumber and payload are required" });
        _logger.LogInformation("[KORS-WEAPONS] LICK sign: section={Section} variant={Variant}", request.SectionNumber, request.Variant);
        try
        {
            var result = await _lick.SignSectionAsync(
                request.SectionNumber,
                request.SectionName ?? $"Section {request.SectionNumber}",
                request.Payload,
                request.Variant ?? "STANDARD",
                ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[KORS-WEAPONS] LICK sign failed for section {Section}", request.SectionNumber);
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>Validate a LICK signature for a Go-Live section.</summary>
    [HttpPost("api/v1/kors/lick/validate")]
    public async Task<IActionResult> LickValidate([FromBody] LickValidateRequest request, CancellationToken ct)
    {
        if (request == null || request.SectionNumber <= 0 || string.IsNullOrEmpty(request.Signature))
            return BadRequest(new { error = "sectionNumber, payload, and signature are required" });
        _logger.LogInformation("[KORS-WEAPONS] LICK validate: section={Section} variant={Variant}", request.SectionNumber, request.Variant);
        try
        {
            var result = await _lick.ValidateSectionSignatureAsync(
                request.SectionNumber,
                request.Payload ?? string.Empty,
                request.Signature,
                request.Variant ?? "STANDARD",
                ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[KORS-WEAPONS] LICK validate failed for section {Section}", request.SectionNumber);
            return StatusCode(500, new { error = ex.Message });
        }
    }

    // ══════════════════════════════════════════════════════════
    // UV WEAPONS
    // ══════════════════════════════════════════════════════════

    /// <summary>Emit a UV section-start event.</summary>
    [HttpPost("api/v1/kors/uv/section/start")]
    public async Task<IActionResult> UvSectionStart([FromBody] UvSectionEventRequest request, CancellationToken ct)
    {
        if (request == null || request.SectionNumber <= 0)
            return BadRequest(new { error = "sectionNumber is required" });
        _logger.LogInformation("[KORS-WEAPONS] UV section start: {Section} {Name}", request.SectionNumber, request.SectionName);
        try
        {
            var result = await _uv.EmitSectionStartEventAsync(request.SectionNumber, request.SectionName ?? $"Section {request.SectionNumber}", ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[KORS-WEAPONS] UV section start failed");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>Emit a UV section-complete event.</summary>
    [HttpPost("api/v1/kors/uv/section/complete")]
    public async Task<IActionResult> UvSectionComplete([FromBody] UvSectionCompleteRequest request, CancellationToken ct)
    {
        if (request == null || request.SectionNumber <= 0)
            return BadRequest(new { error = "sectionNumber is required" });
        _logger.LogInformation("[KORS-WEAPONS] UV section complete: {Section} success={Success}", request.SectionNumber, request.Success);
        try
        {
            var result = await _uv.EmitSectionCompleteEventAsync(
                request.SectionNumber,
                request.SectionName ?? $"Section {request.SectionNumber}",
                request.Success,
                request.Data,
                ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[KORS-WEAPONS] UV section complete failed");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    // ══════════════════════════════════════════════════════════
    // CROSS-VALIDATION WEAPONS
    // ══════════════════════════════════════════════════════════

    /// <summary>Fire cross-validation pipeline-start (pre-flight for a Go-Live run).</summary>
    [HttpPost("api/v1/kors/crossvalidation/pipeline/start")]
    public async Task<IActionResult> CrossValidationPipelineStart(CancellationToken ct)
    {
        _logger.LogInformation("[KORS-WEAPONS] Cross-validation pipeline start");
        try
        {
            await _crossValidation.OnPipelineStartAsync(ct);
            return Ok(new { status = "PIPELINE_START_FIRED", timestamp = DateTime.UtcNow });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[KORS-WEAPONS] Cross-validation pipeline start failed");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>Fire cross-validation section-start hooks (UV + Service Bus pre-notify).</summary>
    [HttpPost("api/v1/kors/crossvalidation/section/start")]
    public async Task<IActionResult> CrossValidationSectionStart([FromBody] CrossValidationSectionRequest request, CancellationToken ct)
    {
        if (request == null || request.SectionNumber <= 0)
            return BadRequest(new { error = "sectionNumber is required" });
        _logger.LogInformation("[KORS-WEAPONS] Cross-validation section start: {Section}", request.SectionNumber);
        try
        {
            await _crossValidation.OnSectionStartAsync(request.SectionNumber, request.SectionName ?? $"Section {request.SectionNumber}", ct);
            return Ok(new { status = "SECTION_START_FIRED", sectionNumber = request.SectionNumber, timestamp = DateTime.UtcNow });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[KORS-WEAPONS] Cross-validation section start failed");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>Fire cross-validation section-complete hooks (LICK sign + UV + Service Bus).</summary>
    [HttpPost("api/v1/kors/crossvalidation/section/complete")]
    public async Task<IActionResult> CrossValidationSectionComplete([FromBody] CrossValidationSectionCompleteRequest request, CancellationToken ct)
    {
        if (request == null || request.SectionNumber <= 0)
            return BadRequest(new { error = "sectionNumber is required" });
        _logger.LogInformation("[KORS-WEAPONS] Cross-validation section complete: {Section} success={Success}", request.SectionNumber, request.Success);
        try
        {
            await _crossValidation.OnSectionCompleteAsync(
                request.SectionNumber,
                request.SectionName ?? $"Section {request.SectionNumber}",
                request.Success,
                request.SectionData,
                ct);
            return Ok(new { status = "SECTION_COMPLETE_FIRED", sectionNumber = request.SectionNumber, success = request.Success, timestamp = DateTime.UtcNow });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[KORS-WEAPONS] Cross-validation section complete failed");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    // ══════════════════════════════════════════════════════════
    // SERVICE BUS WEAPONS
    // ══════════════════════════════════════════════════════════

    /// <summary>Publish a section-start event to Service Bus.</summary>
    [HttpPost("api/v1/kors/servicebus/section/start")]
    public async Task<IActionResult> ServiceBusSectionStart([FromBody] ServiceBusSectionRequest request, CancellationToken ct)
    {
        if (request == null || request.SectionNumber <= 0)
            return BadRequest(new { error = "sectionNumber is required" });
        _logger.LogInformation("[KORS-WEAPONS] Service Bus section start: {Section}", request.SectionNumber);
        try
        {
            var result = await _serviceBus.PublishSectionStartAsync(request.SectionNumber, request.SectionName ?? $"Section {request.SectionNumber}", ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[KORS-WEAPONS] Service Bus section start failed");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>Publish a section-complete event to Service Bus.</summary>
    [HttpPost("api/v1/kors/servicebus/section/complete")]
    public async Task<IActionResult> ServiceBusSectionComplete([FromBody] ServiceBusSectionRequest request, CancellationToken ct)
    {
        if (request == null || request.SectionNumber <= 0)
            return BadRequest(new { error = "sectionNumber is required" });
        _logger.LogInformation("[KORS-WEAPONS] Service Bus section complete: {Section} success={Success}", request.SectionNumber, request.Success);
        try
        {
            var result = await _serviceBus.PublishSectionCompleteAsync(request.SectionNumber, request.SectionName ?? $"Section {request.SectionNumber}", request.Success, request.SectionData, ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[KORS-WEAPONS] Service Bus section complete failed");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    // ══════════════════════════════════════════════════════════
    // GRAPH API WEAPONS
    // ══════════════════════════════════════════════════════════

    /// <summary>Send a Graph API Go-Live start notification.</summary>
    [HttpPost("api/v1/kors/graph/notify/start")]
    public async Task<IActionResult> GraphApiNotifyStart(CancellationToken ct)
    {
        _logger.LogInformation("[KORS-WEAPONS] Graph API go-live start notification");
        try
        {
            var result = await _graphApi.NotifyGoLiveStartAsync(ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[KORS-WEAPONS] Graph API start notify failed");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>Send a Graph API failure alert for a specific Go-Live section.</summary>
    [HttpPost("api/v1/kors/graph/section-failure")]
    public async Task<IActionResult> GraphApiSectionFailure([FromBody] GraphApiSectionFailureRequest request, CancellationToken ct)
    {
        if (request == null || request.SectionNumber <= 0)
            return BadRequest(new { error = "sectionNumber is required" });
        _logger.LogInformation("[KORS-WEAPONS] Graph API section failure alert: {Section}", request.SectionNumber);
        try
        {
            var result = await _graphApi.NotifySectionFailureAsync(request.SectionNumber, request.SectionName ?? $"Section {request.SectionNumber}", request.ErrorMessage ?? "Section failed", ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[KORS-WEAPONS] Graph API section failure alert failed");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>Send a Graph API security event notification (LICK failures, multi-sig issues).</summary>
    [HttpPost("api/v1/kors/graph/security-event")]
    public async Task<IActionResult> GraphApiSecurityEvent([FromBody] GraphApiNotifyRequest request, CancellationToken ct)
    {
        if (request == null || string.IsNullOrEmpty(request.NotificationType))
            return BadRequest(new { error = "notificationType is required" });
        _logger.LogInformation("[KORS-WEAPONS] Graph API security event: {Type}", request.NotificationType);
        try
        {
            var result = await _graphApi.NotifySecurityEventAsync(request.NotificationType, request.Message ?? string.Empty, ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[KORS-WEAPONS] Graph API security event failed");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    // ══════════════════════════════════════════════════════════
    // PIPELINE OVERRIDE WEAPONS
    // ══════════════════════════════════════════════════════════

    /// <summary>Force-refire all cross-validation hooks for a section (replays start + complete).</summary>
    [HttpPost("api/v1/kors/weapons/override/section/{sectionNumber}")]
    public async Task<IActionResult> OverrideSection(int sectionNumber, [FromBody] SectionOverrideRequest request, CancellationToken ct)
    {
        if (sectionNumber <= 0 || sectionNumber > 19)
            return BadRequest(new { error = "sectionNumber must be 1-19" });
        _logger.LogInformation("[KORS-WEAPONS] Pipeline section override: {Section}", sectionNumber);
        try
        {
            var sectionName = request?.SectionName ?? $"Section {sectionNumber}";
            await _crossValidation.OnSectionStartAsync(sectionNumber, sectionName, ct);
            await _crossValidation.OnSectionCompleteAsync(sectionNumber, sectionName, request?.Success ?? true, request?.Data, ct);
            return Ok(new { status = "OVERRIDE_COMPLETE", sectionNumber, sectionName, success = request?.Success ?? true, timestamp = DateTime.UtcNow });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[KORS-WEAPONS] Section override failed for section {Section}", sectionNumber);
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>Arm all weapons — fires pipeline-start + all sync status probes.</summary>
    [HttpPost("api/v1/kors/weapons/arm")]
    public async Task<IActionResult> ArmWeapons(CancellationToken ct)
    {
        _logger.LogInformation("[KORS-WEAPONS] Arming all KORS GoLive weapons");
        try
        {
            await _crossValidation.OnPipelineStartAsync(ct);
            var uetrSync = await _uetrSearch.GetUetrSyncStatusAsync(ct);
            var uvSync = await _uetrSearch.GetUvSyncStatusAsync(ct);
            var railSync = await _uetrSearch.GetRailSyncStatusAsync(ct);
            var ledgerSync = await _uetrSearch.GetLedgerSyncStatusAsync(ct);
            return Ok(new
            {
                status = "WEAPONS_ARMED",
                korsGoLive = "ARMED",
                syncStatus = new { uetr = uetrSync, uv = uvSync, rail = railSync, ledger = ledgerSync },
                timestamp = DateTime.UtcNow
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[KORS-WEAPONS] Arm weapons failed");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>Status of all KORS weapons subsystems.</summary>
    [HttpGet("api/v1/kors/weapons/status")]
    public IActionResult WeaponsStatus() => Ok(new
    {
        status = "READY",
        weapons = new
        {
            uetrSearch = "ARMED",
            lickIntegration = "ARMED",
            uvIntegration = "ARMED",
            crossValidation = "ARMED",
            serviceBus = "ARMED",
            graphApi = "ARMED",
            pipelineOverride = "ARMED"
        },
        timestamp = DateTime.UtcNow
    });
}

// ══════════════════════════════════════════════════════════════════
// Request models
// ══════════════════════════════════════════════════════════════════

public class UetrBatchRequest
{
    public string[] Uetrs { get; set; } = Array.Empty<string>();
}

public class LickSignRequest
{
    public int SectionNumber { get; set; }
    public string? SectionName { get; set; }
    public string? Payload { get; set; }
    public string? Variant { get; set; }
}

public class LickValidateRequest
{
    public int SectionNumber { get; set; }
    public string? Payload { get; set; }
    public string? Signature { get; set; }
    public string? Variant { get; set; }
}

public class UvSectionEventRequest
{
    public int SectionNumber { get; set; }
    public string? SectionName { get; set; }
}

public class UvSectionCompleteRequest
{
    public int SectionNumber { get; set; }
    public string? SectionName { get; set; }
    public bool Success { get; set; }
    public Dictionary<string, object>? Data { get; set; }
}

public class CrossValidationSectionRequest
{
    public int SectionNumber { get; set; }
    public string? SectionName { get; set; }
}

public class CrossValidationSectionCompleteRequest
{
    public int SectionNumber { get; set; }
    public string? SectionName { get; set; }
    public bool Success { get; set; }
    public Dictionary<string, object>? SectionData { get; set; }
}

public class ServiceBusSectionRequest
{
    public int SectionNumber { get; set; }
    public string? SectionName { get; set; }
    public bool Success { get; set; }
    public Dictionary<string, object>? SectionData { get; set; }
}

public class GraphApiNotifyRequest
{
    public string NotificationType { get; set; } = string.Empty;
    public string? Message { get; set; }
}

public class GraphApiSectionFailureRequest
{
    public int SectionNumber { get; set; }
    public string? SectionName { get; set; }
    public string? ErrorMessage { get; set; }
}

public class SectionOverrideRequest
{
    public string? SectionName { get; set; }
    public bool Success { get; set; } = true;
    public Dictionary<string, object>? Data { get; set; }
}
