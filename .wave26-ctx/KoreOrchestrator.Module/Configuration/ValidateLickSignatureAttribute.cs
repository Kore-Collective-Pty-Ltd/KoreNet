using System.Security.Cryptography;
using System.Text;
using Common.Fabric.Security;
using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Mvc.Filters;

namespace KoreOrchestrator.Module.Configuration;

/// <summary>
/// Action filter that validates the LICK HMAC-SHA256 signature on incoming requests.
/// Computes HMAC-SHA256 over the canonical message "{body}\n{timestamp}" (matching
/// LickSigner.Sign / ILickSigner.Verify convention used across the codebase) and compares
/// it to the provided signature. Rejects requests with missing, expired, or invalid signatures.
/// </summary>
[AttributeUsage(AttributeTargets.Method | AttributeTargets.Class, AllowMultiple = false)]
public class ValidateLickSignatureAttribute : ActionFilterAttribute
{
    private const int MaxClockSkewSeconds = 300; // 5 minutes

    public override async Task OnActionExecutionAsync(ActionExecutingContext context, ActionExecutionDelegate next)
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

        // Read the raw request body asynchronously. EnableBuffering() in Program.cs middleware
        // ensures the body is seekable; resetting Position = 0 handles any prior reads.
        request.EnableBuffering();
        request.Body.Position = 0;
        string rawBody;
        using (var reader = new StreamReader(request.Body, Encoding.UTF8, leaveOpen: true))
        {
            rawBody = await reader.ReadToEndAsync();
            request.Body.Position = 0;
        }

        // Compute expected signature: HMAC-SHA256("{canonical}\n{timestamp}")
        // Matches LickSigner.Sign / LickHmac.ComputeHexHmac convention used across codebase:
        //   canonical = LickHmac.Canonicalize(body)
        //   key      = base64-decoded secret (with UTF-8 fallback)
        //   msg      = $"{canonical}\n{ts}"
        //   sig      = Convert.ToHexString(hmac.ComputeHash(...)).ToLowerInvariant()
        byte[] keyBytes;
        try { keyBytes = Convert.FromBase64String(hmacSecret); }
        catch { keyBytes = Encoding.UTF8.GetBytes(hmacSecret); }

        var canonicalBody = Common.Fabric.Security.LickHmac.Canonicalize(rawBody);
        var canonicalMessage = $"{canonicalBody}\n{timestampStr}";
        using var hmac = new HMACSHA256(keyBytes);
        var expectedBytes = hmac.ComputeHash(Encoding.UTF8.GetBytes(canonicalMessage));
        var expectedHex = Convert.ToHexString(expectedBytes).ToLowerInvariant();

        // Parse the provided signature from hex to bytes for constant-time comparison.
        // If the signature is not valid hex or wrong length, reject immediately.
        byte[] signatureBytes;
        try
        {
            signatureBytes = Convert.FromHexString(signature);
        }
        catch (FormatException)
        {
            logger.LogWarning("LICK signature is not valid hex on {Method} {Path}", request.Method, request.Path);
            context.Result = new UnauthorizedObjectResult(new
            {
                error = "LICK signature invalid"
            });
            return;
        }

        // Constant-time comparison on raw HMAC bytes (always 32 bytes each)
        if (signatureBytes.Length != expectedBytes.Length ||
            !CryptographicOperations.FixedTimeEquals(signatureBytes, expectedBytes))
        {
            logger.LogWarning("LICK signature mismatch on {Method} {Path}", request.Method, request.Path);
            context.Result = new UnauthorizedObjectResult(new
            {
                error = "LICK signature invalid"
            });
            return;
        }

        logger.LogInformation("LICK signature validated for {Method} {Path}", request.Method, request.Path);
        await next();
    }
}
