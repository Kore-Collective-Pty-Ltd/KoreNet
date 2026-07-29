<<<<<<< HEAD
using System.ComponentModel.DataAnnotations;
using Common.Fabric.Audit;
using KoreIdBankSettlement.Module.Config;
using KoreIdBankSettlement.Module.Models;
using KoreIdBankSettlement.Module.Orchestration;
using KoreIdBankSettlement.Module.Security;
using KoreIdBankSettlement.Module.Services;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace KoreIdBankSettlement.Module.Controllers;

/// <summary>
/// KoreID Bank Settlement Control API. Every endpoint requires an authenticated
/// Microsoft Entra identity AND server-side confirmation that the caller is
/// <c>Bryan@korenet.cloud</c>. All actions are real production operations — nothing is
/// simulated or fabricated.
/// </summary>
[ApiController]
[Route("api/settlement")]
[Authorize(AuthenticationSchemes = "M365Cookie")]
public sealed class KoreIdBankSettlementController(
    ForceResettleOrchestrator orchestrator,
    IBankConfirmationSlipService bankConfirmation,
    SovereignAuthorizationService authorization,
    ICorrelationService correlation,
    IAuditTrail auditTrail,
    IForcedSettlementAttemptStore attemptStore,
    ModuleConfig config,
    ILogger<KoreIdBankSettlementController> logger) : ControllerBase
{
    /// <summary>Force resettle, resync, PACS.028 nudge, capture bank ack, and reconcile a KoreID.</summary>
    [HttpPost("force-bank-resettle-resync")]
    public async Task<IActionResult> ForceBankResettleResync([FromBody] ForceBankSettlementRequest request, CancellationToken ct)
    {
        var auth = authorization.Authorize(User);
        if (!auth.Authorized)
        {
            await auditTrail.LogSecurityEventAsync("KOREID_SETTLEMENT_UNAUTHORIZED", auth.PrincipalName ?? "unknown",
                new { path = "force-bank-resettle-resync", reason = auth.Reason });
            return StatusCode(StatusCodes.Status403Forbidden, new { error = auth.Reason });
        }

        // Server-authoritative fields are assigned before the attempt ledger write.
        request.RequestedBy = config.AllowedUser;
        request.CorrelationId = string.IsNullOrWhiteSpace(request.CorrelationId) ? correlation.NewCorrelationId() : request.CorrelationId;
        request.IdempotencyKey = string.IsNullOrWhiteSpace(request.IdempotencyKey) ? correlation.NewIdempotencyKey() : request.IdempotencyKey;
        request.RequestedAtUtc = DateTime.UtcNow.ToString("O");

        // Bank request reference is OPTIONAL for the operator. If one is supplied it is
        // used verbatim; otherwise the server generates an auditable reference so the
        // action remains fully traceable without forcing manual entry.
        if (string.IsNullOrWhiteSpace(request.BankRequestReference))
            request.BankRequestReference = GenerateBankRequestReference();

        try
        {
            await attemptStore.StartAsync(request, ct);
        }
        catch (Exception ex)
        {
            logger.LogError(ex, "{CorrelationId} forced settlement attempt ledger unavailable", request.CorrelationId);
            return StatusCode(StatusCodes.Status503ServiceUnavailable, new
            {
                error = "Forced settlement attempt could not be database logged. Execution was blocked fail-closed.",
                request.CorrelationId,
            });
        }

        var validation = Validate(request);
        if (validation is not null)
        {
            var validationResult = new { error = validation, request.CorrelationId };
            await attemptStore.CompleteAsync(request, "REJECTED", validationResult, ct);
            return BadRequest(validationResult);
        }

        var tier = authorization.ResolveSovereignAuthority(request.SovereignOverride);
        logger.LogInformation("{CorrelationId} force settlement by {User} koreId={KoreId} sovereignTier={Tier}",
            request.CorrelationId, request.RequestedBy, request.KoreId, tier);

        var result = await orchestrator.ExecuteAsync(request, ct);
        try
        {
            await attemptStore.CompleteAsync(request, result.OverallStatus, result, ct);
        }
        catch (Exception ex)
        {
            logger.LogError(ex, "{CorrelationId} forced settlement result persistence failed", request.CorrelationId);
            return StatusCode(StatusCodes.Status503ServiceUnavailable, new
            {
                error = "Settlement result could not be database logged. Result is withheld fail-closed.",
                request.CorrelationId,
            });
        }

        // 200 for SUCCESS/PENDING/PARTIAL (real states surfaced to the operator);
        // 4xx/5xx only when the operation could not run at all.
        return result.OverallStatus switch
        {
            "FAILED" => StatusCode(StatusCodes.Status502BadGateway, result),
            "REJECTED" => StatusCode(StatusCodes.Status409Conflict, result),
            _ => Ok(result),
        };
    }

    /// <summary>Retrieve a real bank-issued confirmation / slip for a settled KoreID.</summary>
    [HttpPost("retrieve-bank-confirmation")]
    public async Task<IActionResult> RetrieveBankConfirmation([FromBody] RetrieveBankConfirmationRequest request, CancellationToken ct)
    {
        var auth = authorization.Authorize(User);
        if (!auth.Authorized)
        {
            await auditTrail.LogSecurityEventAsync("KOREID_SETTLEMENT_UNAUTHORIZED", auth.PrincipalName ?? "unknown",
                new { path = "retrieve-bank-confirmation", reason = auth.Reason });
            return StatusCode(StatusCodes.Status403Forbidden, new { error = auth.Reason });
        }

        if (string.IsNullOrWhiteSpace(request.KoreId)) return BadRequest(new { error = "KoreID is required." });
        if (string.IsNullOrWhiteSpace(request.BankName)) return BadRequest(new { error = "Bank Name is required." });
        if (string.IsNullOrWhiteSpace(request.BankRequestReference))
            request.BankRequestReference = GenerateBankRequestReference();
        if (string.IsNullOrWhiteSpace(request.SettlementReference) && string.IsNullOrWhiteSpace(request.Uetr))
            return BadRequest(new { error = "A Settlement Reference or UETR is required to locate the bank-issued confirmation." });

        request.RequestedBy = config.AllowedUser;
        request.CorrelationId = string.IsNullOrWhiteSpace(request.CorrelationId) ? correlation.NewCorrelationId() : request.CorrelationId;

        var tier = authorization.ResolveSovereignAuthority(request.SovereignOverride);
        await auditTrail.LogSecurityEventAsync("KOREID_BANK_CONFIRMATION_RETRIEVE", request.RequestedBy,
            new { request.KoreId, request.BankRequestReference, request.CorrelationId, sovereignTier = tier });

        var result = await bankConfirmation.RetrieveAsync(request, ct);
        result.SovereignOverrideApplied = request.SovereignOverride;

        return result.Status is "NOT_FOUND" or "FAILED"
            ? StatusCode(StatusCodes.Status404NotFound, result)
            : Ok(result);
    }

    private static string? Validate(ForceBankSettlementRequest request)
    {
        if (string.IsNullOrWhiteSpace(request.KoreId)) return "KoreID is required.";
        if (string.IsNullOrWhiteSpace(request.BankName)) return "Bank Name is required.";
        if (string.IsNullOrWhiteSpace(request.SettlementRail)) return "Settlement Rail is required.";
        if (string.IsNullOrWhiteSpace(request.OperatorNotes)) return "Operator Notes are required.";
        if (!request.ForceResettle && !request.ForceResync) return "At least one of forceResettle or forceResync must be true.";
        return null;
    }

    /// <summary>
    /// Generates a server-side, auditable bank request reference used when the operator
    /// does not supply one. Format: <c>AUTO-yyyyMMddHHmmss-XXXXXXXX</c>.
    /// </summary>
    private static string GenerateBankRequestReference() =>
        $"AUTO-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString("N")[..8].ToUpperInvariant()}";
}
=======
using System.ComponentModel.DataAnnotations;
using Common.Fabric.Audit;
using KoreIdBankSettlement.Module.Config;
using KoreIdBankSettlement.Module.Models;
using KoreIdBankSettlement.Module.Orchestration;
using KoreIdBankSettlement.Module.Security;
using KoreIdBankSettlement.Module.Services;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace KoreIdBankSettlement.Module.Controllers;

/// <summary>
/// KoreID Bank Settlement Control API. Every endpoint requires an authenticated
/// Microsoft Entra identity AND server-side confirmation that the caller is
/// <c>Bryan@korenet.cloud</c>. All actions are real production operations — nothing is
/// simulated or fabricated.
/// </summary>
[ApiController]
[Route("api/settlement")]
[Authorize(AuthenticationSchemes = "M365Cookie")]
public sealed class KoreIdBankSettlementController(
    ForceResettleOrchestrator orchestrator,
    IBankConfirmationSlipService bankConfirmation,
    SovereignAuthorizationService authorization,
    ICorrelationService correlation,
    IAuditTrail auditTrail,
    IForcedSettlementAttemptStore attemptStore,
    ModuleConfig config,
    ILogger<KoreIdBankSettlementController> logger) : ControllerBase
{
    /// <summary>Force resettle, resync, PACS.028 nudge, capture bank ack, and reconcile a KoreID.</summary>
    [HttpPost("force-bank-resettle-resync")]
    public async Task<IActionResult> ForceBankResettleResync([FromBody] ForceBankSettlementRequest request, CancellationToken ct)
    {
        var auth = authorization.Authorize(User);
        if (!auth.Authorized)
        {
            await auditTrail.LogSecurityEventAsync("KOREID_SETTLEMENT_UNAUTHORIZED", auth.PrincipalName ?? "unknown",
                new { path = "force-bank-resettle-resync", reason = auth.Reason });
            return StatusCode(StatusCodes.Status403Forbidden, new { error = auth.Reason });
        }

        // Server-authoritative fields are assigned before the attempt ledger write.
        request.RequestedBy = config.AllowedUser;
        request.CorrelationId = string.IsNullOrWhiteSpace(request.CorrelationId) ? correlation.NewCorrelationId() : request.CorrelationId;
        request.IdempotencyKey = string.IsNullOrWhiteSpace(request.IdempotencyKey) ? correlation.NewIdempotencyKey() : request.IdempotencyKey;
        request.RequestedAtUtc = DateTime.UtcNow.ToString("O");

        // Bank request reference is OPTIONAL for the operator. If one is supplied it is
        // used verbatim; otherwise the server generates an auditable reference so the
        // action remains fully traceable without forcing manual entry.
        if (string.IsNullOrWhiteSpace(request.BankRequestReference))
            request.BankRequestReference = GenerateBankRequestReference();

        try
        {
            await attemptStore.StartAsync(request, ct);
        }
        catch (Exception ex)
        {
            logger.LogError(ex, "{CorrelationId} forced settlement attempt ledger unavailable", request.CorrelationId);
            return StatusCode(StatusCodes.Status503ServiceUnavailable, new
            {
                error = "Forced settlement attempt could not be database logged. Execution was blocked fail-closed.",
                request.CorrelationId,
            });
        }

        var validation = Validate(request);
        if (validation is not null)
        {
            var validationResult = new { error = validation, request.CorrelationId };
            await attemptStore.CompleteAsync(request, "REJECTED", validationResult, ct);
            return BadRequest(validationResult);
        }

        var tier = authorization.ResolveSovereignAuthority(request.SovereignOverride);
        logger.LogInformation("{CorrelationId} force settlement by {User} koreId={KoreId} sovereignTier={Tier}",
            request.CorrelationId, request.RequestedBy, request.KoreId, tier);

        var result = await orchestrator.ExecuteAsync(request, ct);
        try
        {
            await attemptStore.CompleteAsync(request, result.OverallStatus, result, ct);
        }
        catch (Exception ex)
        {
            logger.LogError(ex, "{CorrelationId} forced settlement result persistence failed", request.CorrelationId);
            return StatusCode(StatusCodes.Status503ServiceUnavailable, new
            {
                error = "Settlement result could not be database logged. Result is withheld fail-closed.",
                request.CorrelationId,
            });
        }

        // 200 for SUCCESS/PENDING/PARTIAL (real states surfaced to the operator);
        // 4xx/5xx only when the operation could not run at all.
        return result.OverallStatus switch
        {
            "FAILED" => StatusCode(StatusCodes.Status502BadGateway, result),
            "REJECTED" => StatusCode(StatusCodes.Status409Conflict, result),
            _ => Ok(result),
        };
    }

    /// <summary>Retrieve a real bank-issued confirmation / slip for a settled KoreID.</summary>
    [HttpPost("retrieve-bank-confirmation")]
    public async Task<IActionResult> RetrieveBankConfirmation([FromBody] RetrieveBankConfirmationRequest request, CancellationToken ct)
    {
        var auth = authorization.Authorize(User);
        if (!auth.Authorized)
        {
            await auditTrail.LogSecurityEventAsync("KOREID_SETTLEMENT_UNAUTHORIZED", auth.PrincipalName ?? "unknown",
                new { path = "retrieve-bank-confirmation", reason = auth.Reason });
            return StatusCode(StatusCodes.Status403Forbidden, new { error = auth.Reason });
        }

        if (string.IsNullOrWhiteSpace(request.KoreId)) return BadRequest(new { error = "KoreID is required." });
        if (string.IsNullOrWhiteSpace(request.BankName)) return BadRequest(new { error = "Bank Name is required." });
        if (string.IsNullOrWhiteSpace(request.BankRequestReference))
            request.BankRequestReference = GenerateBankRequestReference();
        if (string.IsNullOrWhiteSpace(request.SettlementReference) && string.IsNullOrWhiteSpace(request.Uetr))
            return BadRequest(new { error = "A Settlement Reference or UETR is required to locate the bank-issued confirmation." });

        request.RequestedBy = config.AllowedUser;
        request.CorrelationId = string.IsNullOrWhiteSpace(request.CorrelationId) ? correlation.NewCorrelationId() : request.CorrelationId;

        var tier = authorization.ResolveSovereignAuthority(request.SovereignOverride);
        await auditTrail.LogSecurityEventAsync("KOREID_BANK_CONFIRMATION_RETRIEVE", request.RequestedBy,
            new { request.KoreId, request.BankRequestReference, request.CorrelationId, sovereignTier = tier });

        var result = await bankConfirmation.RetrieveAsync(request, ct);
        result.SovereignOverrideApplied = request.SovereignOverride;

        return result.Status is "NOT_FOUND" or "FAILED"
            ? StatusCode(StatusCodes.Status404NotFound, result)
            : Ok(result);
    }

    private static string? Validate(ForceBankSettlementRequest request)
    {
        if (string.IsNullOrWhiteSpace(request.KoreId)) return "KoreID is required.";
        if (string.IsNullOrWhiteSpace(request.BankName)) return "Bank Name is required.";
        if (string.IsNullOrWhiteSpace(request.SettlementRail)) return "Settlement Rail is required.";
        if (string.IsNullOrWhiteSpace(request.OperatorNotes)) return "Operator Notes are required.";
        if (!request.ForceResettle && !request.ForceResync) return "At least one of forceResettle or forceResync must be true.";
        return null;
    }

    /// <summary>
    /// Generates a server-side, auditable bank request reference used when the operator
    /// does not supply one. Format: <c>AUTO-yyyyMMddHHmmss-XXXXXXXX</c>.
    /// </summary>
    private static string GenerateBankRequestReference() =>
        $"AUTO-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString("N")[..8].ToUpperInvariant()}";
}
>>>>>>> origin/main
