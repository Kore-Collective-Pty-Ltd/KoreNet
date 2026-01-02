using System;
using System.IO;
using System.Text;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Builder;
using Microsoft.AspNetCore.Http;
using Microsoft.Extensions.Logging;
using Common.Fabric.Security;
using Common.Fabric.Audit;

namespace Common.Fabric.Middleware
{
    /// <summary>
    /// LICK Authentication Middleware - Verifies HMAC-SHA256 signatures for protected endpoints
    /// Supports all LICK variants: Standard, UV, OmniView, Omega-Celestial, Sovereign, Liquidity, Settlement
    /// Version 7.7.7 - Omega-Celestial-Sovereign Quantum State
    /// </summary>
    public class LickAuthenticationMiddleware
    {
        private readonly RequestDelegate _next;
        private readonly ILogger<LickAuthenticationMiddleware> _logger;

        public LickAuthenticationMiddleware(RequestDelegate next, ILogger<LickAuthenticationMiddleware> logger)
        {
            _next = next;
            _logger = logger;
        }

        public async Task InvokeAsync(HttpContext context, ILickSigner lickSigner, IAuditTrail auditTrail)
        {
            var path = context.Request.Path.Value ?? "";
            // PRODUCTION: ID generation requires real KoreID service integration
            _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
            throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
            
            // Set trace ID for visibility throughout the request
            context.Items["SentinelTraceId"] = traceId;
            context.Response.Headers["x-sentinel-trace"] = traceId;

            // Check if this is a LICK-protected endpoint
            if (path.Contains("/health/lick") || path.Contains("/api/lick") || context.Request.Headers.ContainsKey("x-lick-sig"))
            {
                var timestamp = context.Request.Headers["x-lick-ts"].FirstOrDefault();
                var signature = context.Request.Headers["x-lick-sig"].FirstOrDefault();
                var lickVariant = context.Request.Headers["x-lick-variant"].FirstOrDefault() ?? "standard";
                var routeHint = context.Request.Headers["x-krpt-route"].FirstOrDefault() ?? "default";

                // For GET requests without signature, return authentication requirements
                if (string.IsNullOrEmpty(signature) && context.Request.Method == "GET" && path.Contains("/health/lick"))
                {
                    await ReturnLickCapabilities(context, traceId, lickVariant);
                    return;
                }

                // Validate LICK signature if provided
                if (!string.IsNullOrEmpty(signature) && !string.IsNullOrEmpty(timestamp))
                {
                    var body = await GetRequestBody(context);
                    
                    if (!long.TryParse(timestamp, out var ts))
                    {
                        await ReturnLickError(context, traceId, "Invalid timestamp format", 400);
                        await auditTrail.LogAsync("LickAuthenticationFailed", new
                        {
                            traceId,
                            path,
                            reason = "Invalid timestamp format",
                            lickVariant
                        });
                        return;
                    }

                    var isValid = lickSigner.Verify(body, ts, signature);

                    if (!isValid)
                    {
                        await ReturnLickError(context, traceId, "Invalid LICK signature", 401);
                        await auditTrail.LogAsync("LickAuthenticationFailed", new
                        {
                            traceId,
                            path,
                            reason = "Invalid signature",
                            lickVariant,
                            timestamp = ts
                        });
                        return;
                    }

                    // Set authentication context for downstream handlers
                    context.Items["LickAuthenticated"] = true;
                    context.Items["LickVariant"] = lickVariant;
                    context.Items["LickTimestamp"] = ts;
                    context.Items["LickRouteHint"] = routeHint;

                    await auditTrail.LogAsync("LickAuthenticationSucceeded", new
                    {
                        traceId,
                        path,
                        lickVariant,
                        timestamp = ts,
                        routeHint
                    });

                    _logger.LogInformation("LICK authentication succeeded for {Path} with variant {Variant}, trace {TraceId}",
                        path, lickVariant, traceId);
                }
            }

            await _next(context);
        }

        private async Task<string> GetRequestBody(HttpContext context)
        {
            if (context.Request.Method == "GET")
            {
                return string.Empty;
            }

            context.Request.EnableBuffering();
            using var reader = new StreamReader(context.Request.Body, Encoding.UTF8, leaveOpen: true);
            var body = await reader.ReadToEndAsync();
            context.Request.Body.Position = 0;
            return body;
        }

        private async Task ReturnLickCapabilities(HttpContext context, string traceId, string requestedVariant)
        {
            context.Response.StatusCode = 200;
            context.Response.ContentType = "application/json";

            var response = new
            {
                status = "lick-capabilities",
                authenticated = false,
                traceId,
                requestedVariant,
                message = "LICK authentication required. Provide x-lick-ts and x-lick-sig headers.",
                authentication = new
                {
                    required = true,
                    algorithm = "HMAC-SHA256",
                    timestampHeader = "x-lick-ts",
                    signatureHeader = "x-lick-sig",
                    traceHeader = "x-sentinel-trace",
                    variantHeader = "x-lick-variant",
                    routeHeader = "x-krpt-route",
                    signatureFormat = "hex",
                    messageFormat = "body + newline + timestamp"
                },
                supportedVariants = new
                {
                    standard = new { enabled = true, description = "Standard LICK with HMAC-SHA256" },
                    uv = new { enabled = true, description = "Universal Visibility LICK with real-time tracking" },
                    omniView = new { enabled = true, description = "OmniView LICK with cross-layer visibility" },
                    omegaCelestial = new { enabled = true, description = "Omega-Celestial sovereign-level LICK" },
                    omegaUltraPrimeInfinity = new { enabled = true, description = "Enhanced sovereign tier with military-grade security" },
                    sovereign = new { enabled = true, description = "Zero-trust LICK with primeval audit" },
                    liquidity = new { enabled = true, description = "Liquidity bridge LICK for crypto movement" },
                    settlement = new { enabled = true, description = "Universal settlement LICK with T+0 support" }
                },
                keyDomains = new
                {
                    standard = "lick.korenet.cloud",
                    uv = "uv.lick.korenet.cloud",
                    omniView = "omniview.lick.korenet.cloud",
                    omegaCelestial = "omega.lick.korenet.cloud",
                    sovereign = "sovereign.lick.korenet.cloud"
                },
                visibility = new
                {
                    apoStates = new[] { "VISIBLE", "DEPENDABLE", "AVAILABLE", "SPENDABLE" },
                    totalVisibility = true,
                    realTimeTracking = true,
                    auditTrailEnabled = true
                }
            };

            await context.Response.WriteAsJsonAsync(response);
        }

        private async Task ReturnLickError(HttpContext context, string traceId, string message, int statusCode)
        {
            context.Response.StatusCode = statusCode;
            context.Response.ContentType = "application/json";

            var response = new
            {
                status = "error",
                authenticated = false,
                traceId,
                error = message,
                statusCode,
                timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds(),
                authentication = new
                {
                    required = true,
                    algorithm = "HMAC-SHA256",
                    timestampHeader = "x-lick-ts",
                    signatureHeader = "x-lick-sig"
                }
            };

            await context.Response.WriteAsJsonAsync(response);
        }
    }

    /// <summary>
    /// Extension methods for adding LICK authentication middleware
    /// </summary>
    public static class LickAuthenticationMiddlewareExtensions
    {
        public static IApplicationBuilder UseLickAuthentication(this IApplicationBuilder builder)
        {
            return builder.UseMiddleware<LickAuthenticationMiddleware>();
        }
    }
}
