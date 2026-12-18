using System.Text.Json;
using Microsoft.AspNetCore.Authorization;
using global::Common.Fabric.GBCC;
using Microsoft.AspNetCore.Mvc;

namespace KoreNet.API.Controllers;

/// <summary>
/// Inbound Teams slash-command surface for the GBCC authority control plane.
///
/// This is the command half of GBCC's two-way Teams integration:
/// outbound GBCC control-plane events are bridged into <c>korenet-teams-events</c>
/// by <see cref="Services.GbccTeamsBridgeService"/>, and privileged operator
/// commands land here from Teams Outgoing Webhooks / Action.Submit callbacks.
/// </summary>
[ApiController]
[Route("api/v1/gbcc/teams")]
[Authorize]
public sealed class GbccTeamsCommandsController : ControllerBase
{
    private readonly IGBCCAuthorityControlPlaneService _gbcc;
    private readonly ILogger<GbccTeamsCommandsController> _logger;

    public GbccTeamsCommandsController(
        IGBCCAuthorityControlPlaneService gbcc,
        ILogger<GbccTeamsCommandsController> logger)
    {
        _gbcc = gbcc;
        _logger = logger;
    }
    [HttpPost("commands")]
    public async Task<IActionResult> HandleCommandAsync(
        [FromBody] GbccTeamsCommandRequest req,
        CancellationToken ct)
    {
        if (req is null || string.IsNullOrWhiteSpace(req.Text))
        {
            return BadRequest(BuildResponse(
                "Empty command. Try `/gbcc status`, `/gbcc holds`, `/gbcc hold <scope> <reason>`, `/gbcc release <holdId>`, or `/gbcc mode <mode>`."));
        }

        var parts = req.Text.Trim().Split(' ', StringSplitOptions.RemoveEmptyEntries);
        if (parts.Length < 2 || !string.Equals(parts[0], "/gbcc", StringComparison.OrdinalIgnoreCase))
        {
            return BadRequest(BuildResponse(
                "Unknown command. Supported: `/gbcc status|holds|hold|release|mode ...`."));
        }

        var verb = parts[1].ToLowerInvariant();

        if (string.IsNullOrWhiteSpace(req.LickSignature))
        {
            return Unauthorized(BuildResponse(
                $"LICK signature required for `/gbcc {verb}`. All GBCC commands are privileged."));
        }

        try
        {
            return verb switch
            {
                "status" => await HandleStatusAsync(req, ct),
                "holds" => await HandleHoldsAsync(req, ct),
                "hold" => await HandleHoldAsync(parts, req, ct),
                "release" => await HandleReleaseAsync(parts, req, ct),
                "mode" => await HandleModeAsync(parts, req, ct),
                _ => BadRequest(BuildResponse(
                    $"Unknown verb `{verb}`. Supported: status, holds, hold, release, mode."))
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex,
                "GbccTeamsCommandsController failed for verb={Verb} text={Text}",
                verb,
                req.Text);
            return StatusCode(500, BuildResponse($"Internal error: {ex.Message}"));
        }
    }

    private async Task<IActionResult> HandleStatusAsync(GbccTeamsCommandRequest req, CancellationToken ct)
    {
        _ = req;
        var status = await _gbcc.GetControlPlaneStatusAsync(ct);

        return Ok(BuildResponse($"```json\n{JsonSerializer.Serialize(status, PrettyJson)}\n```"));
    }

    private async Task<IActionResult> HandleHoldsAsync(GbccTeamsCommandRequest req, CancellationToken ct)
    {
        _ = req;
        var status = await _gbcc.GetEmergencyHoldStatusAsync(ct);

        return Ok(BuildResponse($"```json\n{JsonSerializer.Serialize(status, PrettyJson)}\n```"));
    }

    private async Task<IActionResult> HandleHoldAsync(
        string[] parts,
        GbccTeamsCommandRequest req,
        CancellationToken ct)
    {
        if (parts.Length < 4)
        {
            return BadRequest(BuildResponse(
                "Usage: `/gbcc hold <transaction|bank|corridor|system> <reason>` (LICK + GBCC chair signatures required)"));
        }

        if (string.IsNullOrWhiteSpace(req.GbccChairSignature))
        {
            return Unauthorized(BuildResponse(
                "GBCC chair signature required for `/gbcc hold`."));
        }

        if (!TryParseScope(parts[2], out var scope))
        {
            return BadRequest(BuildResponse(
                $"Unknown hold scope `{parts[2]}`. Supported: transaction, bank, corridor, system."));
        }

        var reason = string.Join(' ', parts.Skip(3));
        var result = await _gbcc.ActivateEmergencyHoldAsync(new EmergencyHoldRequest
        {
            Reason = reason,
            Scope = scope,
            TargetKoreId = req.TargetKoreId,
            TargetBankSwift = req.TargetBankSwift,
            TargetCorridorId = req.TargetCorridorId,
            GBCCChairSignature = req.GbccChairSignature!,
            LickSignature = req.LickSignature!,
            ExpiresAt = req.ExpiresAt,
            ActivatedBy = ResolveActor(req)
        }, ct);

        return result.Success
            ? Ok(BuildResponse($"Activated GBCC hold `{result.HoldId}` for scope `{scope}` until `{result.ExpiresAt:O}`."))
            : BadRequest(BuildResponse($"Hold activation failed: {result.ErrorCode ?? result.ErrorMessage}"));
    }

    private async Task<IActionResult> HandleReleaseAsync(
        string[] parts,
        GbccTeamsCommandRequest req,
        CancellationToken ct)
    {
        if (parts.Length < 3)
        {
            return BadRequest(BuildResponse(
                "Usage: `/gbcc release <holdId>` (LICK signature required)"));
        }

        var result = await _gbcc.DeactivateEmergencyHoldAsync(parts[2], ResolveActor(req), ct);

        return result.Success
            ? Ok(BuildResponse($"Released GBCC hold `{parts[2]}` at `{result.DeactivatedAt:O}`."))
            : BadRequest(BuildResponse($"Hold release failed: {result.ErrorCode ?? result.ErrorMessage}"));
    }

    private async Task<IActionResult> HandleModeAsync(
        string[] parts,
        GbccTeamsCommandRequest req,
        CancellationToken ct)
    {
        if (parts.Length < 3)
        {
            return BadRequest(BuildResponse(
                "Usage: `/gbcc mode <passive|standard|aggressive|emergency>` (LICK signature required)"));
        }

        if (!Enum.TryParse<GBCCControlPlaneMode>(parts[2], true, out var mode))
        {
            return BadRequest(BuildResponse(
                $"Unknown GBCC mode `{parts[2]}`. Supported: passive, standard, aggressive, emergency."));
        }

        var result = await _gbcc.SetControlPlaneModeAsync(mode, ResolveActor(req), ct);

        return result.Success
            ? Ok(BuildResponse($"GBCC mode changed from `{result.PreviousMode}` to `{result.NewMode}`."))
            : BadRequest(BuildResponse($"Mode change failed: {result.ErrorCode ?? result.ErrorMessage}"));
    }

    private static bool TryParseScope(string value, out GBCCDecisionScope scope)
    {
        scope = value.ToLowerInvariant() switch
        {
            "transaction" => GBCCDecisionScope.TRANSACTION,
            "bank" => GBCCDecisionScope.BANK,
            "corridor" => GBCCDecisionScope.CORRIDOR,
            "system" => GBCCDecisionScope.SYSTEM,
            _ => default
        };

        return value.Equals("transaction", StringComparison.OrdinalIgnoreCase) ||
               value.Equals("bank", StringComparison.OrdinalIgnoreCase) ||
               value.Equals("corridor", StringComparison.OrdinalIgnoreCase) ||
               value.Equals("system", StringComparison.OrdinalIgnoreCase);
    }

    private static string ResolveActor(GbccTeamsCommandRequest req)
        => !string.IsNullOrWhiteSpace(req.ActorDisplayName)
            ? req.ActorDisplayName!
            : !string.IsNullOrWhiteSpace(req.ActorAadId)
                ? req.ActorAadId!
                : "TEAMS_GBCC_OPERATOR";

    private static GbccTeamsCommandResponse BuildResponse(string text) => new("message", text);

    private static readonly JsonSerializerOptions PrettyJson = new() { WriteIndented = true };
}

public sealed record GbccTeamsCommandRequest(
    string Text,
    string? LickSignature = null,
    string? GbccChairSignature = null,
    string? ActorAadId = null,
    string? ActorDisplayName = null,
    string? TargetKoreId = null,
    string? TargetBankSwift = null,
    string? TargetCorridorId = null,
    DateTime? ExpiresAt = null,
    string? CorrelationId = null);

public sealed record GbccTeamsCommandResponse(string Type, string Text);
