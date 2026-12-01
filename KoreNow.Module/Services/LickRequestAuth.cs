using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.AspNetCore.Http;
using Microsoft.AspNetCore.Mvc;

namespace KoreNow.Module.Services;

/// <summary>
/// Shared LICK authentication for the /v8 surface — the same fail-closed
/// contract as the estate settlement surface: x-lick-ts + x-lick-sig headers
/// must verify over the canonical body (empty string for GETs). Returns a
/// 401 result on any failure, null when authenticated. Audits both paths.
/// </summary>
public sealed class LickRequestAuth
{
    private readonly ILickSigner _lick;
    private readonly IAuditTrail _audit;

    public LickRequestAuth(ILickSigner lick, IAuditTrail audit)
    {
        _lick = lick;
        _audit = audit;
    }

    public async Task<IActionResult?> RequireAsync(HttpRequest request, string body, string scope)
    {
        var ts = request.Headers["x-lick-ts"].FirstOrDefault();
        var sig = request.Headers["x-lick-sig"].FirstOrDefault();

        if (string.IsNullOrEmpty(ts) || string.IsNullOrEmpty(sig) ||
            !long.TryParse(ts, out var tsVal) ||
            !_lick.Verify(body, tsVal, sig))
        {
            await _audit.LogAsync("KoreNow.V8LickAuthFailed", new
            {
                scope,
                path = request.Path.Value,
                method = request.Method,
                hasTimestamp = !string.IsNullOrEmpty(ts),
                hasSignature = !string.IsNullOrEmpty(sig)
            });
            return new UnauthorizedObjectResult(new { error = "valid x-lick-ts and x-lick-sig headers required" });
        }

        await _audit.LogAsync("KoreNow.V8LickAuthSucceeded", new
        {
            scope,
            path = request.Path.Value,
            method = request.Method
        });
        return null;
    }
}
