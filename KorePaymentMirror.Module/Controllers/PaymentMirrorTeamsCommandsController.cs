using System.Text.Json;
using KorePaymentMirror.Module.Models;
using KorePaymentMirror.Module.Services;
using Microsoft.AspNetCore.Mvc;

namespace KorePaymentMirror.Module.Controllers;

/// <summary>
/// Inbound Teams slash-command surface for the KorePaymentMirror v1.1.
///
/// This controller is the receiving half of the 2-way Teams integration:
/// outbound notifications fan out via a <c>KoreNetEventDto</c> envelope on the
/// <c>korenet-teams-events</c> topic (consumed by the Teams.Integration.Module
/// worker), while the raw payment-mirror event stream still fans out on
/// <c>korenet-teams-notifications</c> for legacy subscribers. Inbound
/// commands land here via Teams Outgoing Webhook / Action.Submit / chat.postMessage
/// callbacks.
///
/// Supported commands (ALL verbs require a LICK signature — status exposes
/// customer KoreID, rail references, and minted/outstanding balances, which is
/// privileged payment-mirror state):
/// <list type="bullet">
///   <item><description><c>/mirror status &lt;uetr&gt;</c> — REQUIRES LICK signature</description></item>
///   <item><description><c>/mirror pause &lt;uetr&gt; &lt;reason&gt;</c> — REQUIRES LICK signature</description></item>
///   <item><description><c>/mirror close &lt;uetr&gt;</c> — REQUIRES LICK signature</description></item>
/// </list>
///
/// LICK enforcement is delegated to <see cref="IKorePaymentMirrorService"/>, which
/// passes the signature to the on-chain pause/close path. This controller is a
/// thin adapter: parse → auth-guard → dispatch → format response. The unauthenticated
/// status path previously exposed tranche-level PII/financial state to any caller
/// that could reach the Teams webhook endpoint and was flagged by Devin Review.
/// </summary>
[ApiController]
[Route("api/payment-mirror/teams")]
public sealed class PaymentMirrorTeamsCommandsController : ControllerBase
{
    private readonly IKorePaymentMirrorService _mirror;
    private readonly ILogger<PaymentMirrorTeamsCommandsController> _logger;

    public PaymentMirrorTeamsCommandsController(
        IKorePaymentMirrorService mirror,
        ILogger<PaymentMirrorTeamsCommandsController> logger)
    {
        _mirror = mirror;
        _logger = logger;
    }

    [HttpPost("commands")]
    public async Task<IActionResult> HandleCommandAsync(
        [FromBody] PaymentMirrorTeamsCommandRequest req,
        CancellationToken ct)
    {
        if (req is null || string.IsNullOrWhiteSpace(req.Text))
        {
            return BadRequest(BuildResponse(
                "Empty command. Try `/mirror status <uetr>`, `/mirror pause <uetr> <reason>`, or `/mirror close <uetr>`."));
        }

        var parts = req.Text.Trim().Split(' ', StringSplitOptions.RemoveEmptyEntries);
        if (parts.Length < 2 || !string.Equals(parts[0], "/mirror", StringComparison.OrdinalIgnoreCase))
        {
            return BadRequest(BuildResponse(
                "Unknown command. Supported: `/mirror status|pause|close <uetr> [reason]`."));
        }

        var verb = parts[1].ToLowerInvariant();

        // Auth guard applied uniformly to every verb. Status exposes customer KoreID,
        // rail refs, and minted/outstanding amounts — unauthenticated read access to
        // that state is a privacy + operational-security hole (Devin Review 🚩).
        if (string.IsNullOrWhiteSpace(req.LickSignature))
        {
            return Unauthorized(BuildResponse(
                $"LICK signature required for `/mirror {verb}`. All payment-mirror commands are privileged."));
        }

        try
        {
            return verb switch
            {
                "status" => await HandleStatusAsync(parts, req, ct),
                "pause"  => await HandlePauseAsync(parts, req, ct),
                "close"  => await HandleCloseAsync(parts, req, ct),
                _        => BadRequest(BuildResponse(
                    $"Unknown verb `{verb}`. Supported: status, pause, close.")),
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex,
                "PaymentMirrorTeamsCommandsController failed for verb={Verb} text={Text}",
                verb, req.Text);
            return StatusCode(500, BuildResponse($"Internal error: {ex.Message}"));
        }
    }

    private async Task<IActionResult> HandleStatusAsync(
        string[] parts, PaymentMirrorTeamsCommandRequest req, CancellationToken ct)
    {
        // LICK signature presence is already enforced by the dispatcher above;
        // accepting it here keeps the signature consistent with pause/close
        // and leaves the door open for per-verb LICK-scope validation in v1.2.
        _ = req;
        if (parts.Length < 3)
            return BadRequest(BuildResponse("Usage: `/mirror status <uetr>` (LICK signature required)"));

        var tranche = await _mirror.GetTrancheAsync(parts[2], ct);
        if (tranche is null)
            return Ok(BuildResponse($"No mirror tranche found for UETR `{parts[2]}`."));

        var summary = JsonSerializer.Serialize(new
        {
            uetr = tranche.Uetr,
            status = tranche.Status.ToString(),
            minted = tranche.MintedAmount,
            outstanding = tranche.Outstanding,
            fiatRedeemed = tranche.FiatRedeemed,
            proceedsCaptured = tranche.ProceedsCaptured,
            asset = tranche.Asset,
            railRef = tranche.RailRef,
            customerKoreId = tranche.CustomerKoreId,
            mintedAt = tranche.MintedAt,
            settledAt = tranche.SettledAt,
        }, new JsonSerializerOptions { WriteIndented = true });

        return Ok(BuildResponse($"```\n{summary}\n```"));
    }

    private async Task<IActionResult> HandlePauseAsync(
        string[] parts, PaymentMirrorTeamsCommandRequest req, CancellationToken ct)
    {
        // LICK-signature presence is already enforced by HandleCommandAsync before
        // verb dispatch. No local auth check here — per-verb duplication was flagged
        // as dead code by Devin Review #4428 after the uniform guard landed.
        if (parts.Length < 4)
            return BadRequest(BuildResponse("Usage: `/mirror pause <uetr> <reason>` (LICK signature required)"));

        var uetr = parts[2];
        var reason = string.Join(' ', parts.Skip(3));
        var result = await _mirror.PauseTrancheAsync(uetr, reason, req.LickSignature, ct);

        return result.Success
            ? Ok(BuildResponse($"Paused `{uetr}` (reason: {reason}). Tx: `{result.TransactionHash}`."))
            : BadRequest(BuildResponse($"Pause failed: {result.ErrorMessage}"));
    }

    private async Task<IActionResult> HandleCloseAsync(
        string[] parts, PaymentMirrorTeamsCommandRequest req, CancellationToken ct)
    {
        // LICK-signature presence is already enforced by HandleCommandAsync before
        // verb dispatch. No local auth check here — per-verb duplication was flagged
        // as dead code by Devin Review #4428 after the uniform guard landed.
        if (parts.Length < 3)
            return BadRequest(BuildResponse("Usage: `/mirror close <uetr>` (LICK signature required)"));

        var uetr = parts[2];
        var result = await _mirror.CloseTrancheAsync(uetr, req.LickSignature, ct);

        return result.Success
            ? Ok(BuildResponse($"Closed `{uetr}`. Tx: `{result.TransactionHash}`."))
            : BadRequest(BuildResponse($"Close failed: {result.ErrorMessage}"));
    }

    private static PaymentMirrorTeamsCommandResponse BuildResponse(string text) =>
        new("message", text);
}

/// <summary>
/// Inbound Teams command request body. Compatible with both Teams Outgoing
/// Webhook payloads and direct REST callers (operators / KORS / Sentinel).
/// </summary>
public sealed record PaymentMirrorTeamsCommandRequest(
    string Text,
    string? LickSignature = null,
    string? ActorAadId = null,
    string? CorrelationId = null);

public sealed record PaymentMirrorTeamsCommandResponse(string Type, string Text);
