using System.IO;
using System.Linq;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using KoreNow.Module.Services;
using Microsoft.AspNetCore.Mvc;

namespace KoreNow.Module.Controllers;

/// <summary>
/// KoreNow settlement delivery surface — real Wise execution endpoints.
/// Every endpoint requires a valid LICK HMAC signature (x-lick-ts + x-lick-sig
/// over the raw request body; empty body for GETs — the estate convention).
/// State-changing calls carry correlation + idempotency keys, LICK-sign
/// outbound payloads, and audit every step. Fails closed on missing
/// credentials, missing/invalid signatures, unfundable states, or
/// insufficient balance.
/// </summary>
[ApiController]
[Route("api/korenow/settlement")]
public sealed class WiseSettlementController : ControllerBase
{
    private static readonly JsonSerializerOptions JsonOpts = new() { PropertyNameCaseInsensitive = true };

    private readonly IWiseDirectService _wise;
    private readonly ILickSigner _lick;
    private readonly IAuditTrail _audit;

    public WiseSettlementController(IWiseDirectService wise, ILickSigner lick, IAuditTrail audit)
    {
        _wise = wise;
        _lick = lick;
        _audit = audit;
    }

    /// <summary>Live Wise account balances (read-only, LICK-signed caller required).</summary>
    [HttpGet("wise/balances")]
    public async Task<IActionResult> GetBalances(CancellationToken ct)
    {
        var auth = await RequireLick(string.Empty);
        if (auth != null) return auth;

        var result = await _wise.GetBalancesAsync(ct);
        if (!result.Success)
            return StatusCode(502, new { error = result.Error });
        return Ok(new { balances = result.Balances, timestamp = System.DateTimeOffset.UtcNow });
    }

    /// <summary>Live status of a Wise transfer (read-only, LICK-signed caller required).</summary>
    [HttpGet("wise/transfers/{transferId}")]
    public async Task<IActionResult> GetTransfer(string transferId, CancellationToken ct)
    {
        var auth = await RequireLick(string.Empty);
        if (auth != null) return auth;

        var result = await _wise.GetTransferStatusAsync(transferId, ct);
        if (!result.Success)
            return NotFound(new { error = result.Error });
        return Ok(result.Transfer);
    }

    /// <summary>
    /// Fund an existing Wise transfer from account balance (state-changing).
    /// Requires a valid LICK signature over the exact request body.
    /// Preflights transfer state + balance; fails closed with 422 on
    /// insufficient funds or non-fundable status.
    /// </summary>
    [HttpPost("wise/fund")]
    public async Task<IActionResult> FundTransfer(CancellationToken ct)
    {
        string rawBody;
        using (var reader = new StreamReader(Request.Body, Encoding.UTF8))
            rawBody = await reader.ReadToEndAsync();

        var auth = await RequireLick(rawBody);
        if (auth != null) return auth;

        WiseFundRequest? request;
        try
        {
            request = JsonSerializer.Deserialize<WiseFundRequest>(rawBody, JsonOpts);
        }
        catch (JsonException)
        {
            return BadRequest(new { error = "invalid JSON body" });
        }

        if (string.IsNullOrWhiteSpace(request?.TransferId))
            return BadRequest(new { error = "transferId is required" });

        var correlationId = request.CorrelationId
            ?? Request.Headers["X-Correlation-Id"].FirstOrDefault();

        var result = await _wise.FundTransferAsync(
            request.TransferId, correlationId, request.IdempotencyKey, ct);

        if (!result.Success)
            return UnprocessableEntity(new
            {
                funded = false,
                transferId = request.TransferId,
                transferStatus = result.Status,
                error = result.Error
            });

        return Ok(new
        {
            funded = true,
            transferId = request.TransferId,
            outcome = result.Outcome,
            transferStatus = result.Status
        });
    }

    /// <summary>
    /// Enforces the estate LICK contract: x-lick-ts + x-lick-sig must be present
    /// and verify over the canonical body (empty string for GETs). Fail-closed:
    /// returns a 401 result on any failure, null when authenticated.
    /// </summary>
    private async Task<IActionResult?> RequireLick(string body)
    {
        var ts = Request.Headers["x-lick-ts"].FirstOrDefault();
        var sig = Request.Headers["x-lick-sig"].FirstOrDefault();

        if (string.IsNullOrEmpty(ts) || string.IsNullOrEmpty(sig) ||
            !long.TryParse(ts, out var tsVal) ||
            !_lick.Verify(body, tsVal, sig))
        {
            await _audit.LogAsync("KoreNow.WiseLickAuthFailed", new
            {
                path = Request.Path.Value,
                method = Request.Method,
                hasTimestamp = !string.IsNullOrEmpty(ts),
                hasSignature = !string.IsNullOrEmpty(sig)
            });
            return Unauthorized(new { error = "valid x-lick-ts and x-lick-sig headers required" });
        }

        await _audit.LogAsync("KoreNow.WiseLickAuthSucceeded", new
        {
            path = Request.Path.Value,
            method = Request.Method
        });
        return null;
    }
}

public sealed class WiseFundRequest
{
    public string? TransferId { get; set; }
    public string? CorrelationId { get; set; }
    public string? IdempotencyKey { get; set; }
}
