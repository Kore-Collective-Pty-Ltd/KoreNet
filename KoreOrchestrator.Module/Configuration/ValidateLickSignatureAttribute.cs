using System.Security.Cryptography;
using System.Text;
using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Mvc.Filters;

namespace KoreOrchestrator.Module.Configuration;

/// <summary>
/// Action filter that validates the LICK HMAC-SHA256 signature on incoming requests.
/// Computes HMAC-SHA256 over the canonical message "{method}|{path}|{timestamp}" and compares
/// it to the provided signature. Rejects requests with missing, expired, or invalid signatures.
/// </summary>
[AttributeUsage(AttributeTargets.Method | AttributeTargets.Class, AllowMultiple = false)]
public class ValidateLickSignatureAttribute : ActionFilterAttribute
{
    private const int MaxClockSkewSeconds = 300; // 5 minutes

    public override void OnActionExecuting(ActionExecutingContext context)
    {
        var configuration = context.HttpContext.RequestServices.GetRequiredService<IConfiguration>();
        var logger = context.HttpContext.RequestServices
            .GetRequiredService<ILoggerFactory>()
            .CreateLogger<ValidateLickSignatureAttribute>();

        var hmacSecret = configuration["LICK:HmacSecret"]
            ?? Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY");

        if (string.IsNullOrEmpty(hmacSecret))
        {
            logger.LogError("LICK HMAC secret not configured — rejecting request");
            context.Result = new ObjectResult(new { error = "Internal server error" })
            {
                StatusCode = 500
            };
            return;
        }

        // Extract signature and timestamp from query string or headers
        var request = context.HttpContext.Request;
        var signature = request.Query["lickSignature"].FirstOrDefault()
            ?? request.Headers["x-lick-sig"].FirstOrDefault();
        var timestampStr = request.Query["lickTimestamp"].FirstOrDefault()
            ?? request.Headers["x-lick-ts"].FirstOrDefault();

        if (string.IsNullOrEmpty(signature))
        {
            logger.LogWarning("LICK signature missing on {Method} {Path}", request.Method, request.Path);
            context.Result = new UnauthorizedObjectResult(new
            {
                error = "LICK signature required",
                hint = "Provide lickSignature query parameter or x-lick-sig header"
            });
            return;
        }

        if (string.IsNullOrEmpty(timestampStr) || !long.TryParse(timestampStr, out var epochSeconds))
        {
            logger.LogWarning("LICK timestamp missing or invalid on {Method} {Path}", request.Method, request.Path);
            context.Result = new UnauthorizedObjectResult(new
            {
                error = "LICK timestamp required",
                hint = "Provide lickTimestamp query parameter or x-lick-ts header as Unix epoch seconds"
            });
            return;
        }

        // Check clock skew using Unix epoch (consistent with LickSigner and all other LICK callers)
        var nowEpoch = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
        var diff = nowEpoch - epochSeconds;
        if (diff < -MaxClockSkewSeconds || diff > MaxClockSkewSeconds)
        {
            logger.LogWarning("LICK timestamp expired: diff={Diff}s, max={Max}s", diff, MaxClockSkewSeconds);
            context.Result = new UnauthorizedObjectResult(new
            {
                error = "LICK signature expired",
                skewSeconds = Math.Abs(diff),
                maxSkewSeconds = MaxClockSkewSeconds
            });
            return;
        }

        // Compute expected signature: HMAC-SHA256("{method}|{path}|{timestamp}")
        var canonicalMessage = $"{request.Method}|{request.Path}|{timestampStr}";
        using var hmac = new HMACSHA256(Encoding.UTF8.GetBytes(hmacSecret));
        var expectedSignature = Convert.ToHexString(
            hmac.ComputeHash(Encoding.UTF8.GetBytes(canonicalMessage))).ToLowerInvariant();

        // Constant-time comparison
        if (!CryptographicOperations.FixedTimeEquals(
            Encoding.UTF8.GetBytes(signature.ToLowerInvariant()),
            Encoding.UTF8.GetBytes(expectedSignature)))
        {
            logger.LogWarning("LICK signature mismatch on {Method} {Path}", request.Method, request.Path);
            context.Result = new UnauthorizedObjectResult(new
            {
                error = "LICK signature invalid"
            });
            return;
        }

        logger.LogInformation("LICK signature validated for {Method} {Path}", request.Method, request.Path);
        base.OnActionExecuting(context);
    }
}
