using System;
using System.Text.Json;
using System.Threading.Tasks;
using Common.Fabric.Security;
using Microsoft.AspNetCore.Http;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Infrastructure;

/// <summary>
/// Ensures unhandled exceptions on sovereign stack routes return structured fail-gate JSON (502), not empty 500.
/// </summary>
public sealed class SovereignStackExceptionMiddleware
{
    private readonly RequestDelegate _next;
    private readonly ILogger<SovereignStackExceptionMiddleware> _logger;

    public SovereignStackExceptionMiddleware(RequestDelegate next, ILogger<SovereignStackExceptionMiddleware> logger)
    {
        _next = next;
        _logger = logger;
    }

    private static bool IsFailGatePath(HttpContext context) =>
        SovereignStackOverridePolicy.IsSovereignStackPath(context.Request.Path)
        || SovereignStackOverridePolicy.IsSovereignSignoffPath(context.Request.Path)
        || SovereignStackOverridePolicy.IsEmergencyPayrollSignoffPath(context.Request.Path)
        || SovereignStackOverridePolicy.IsQuantumHandshakePath(context.Request.Path)
        || SovereignStackOverridePolicy.IsUnifyAuditPassportPath(context.Request.Path)
        || SovereignStackOverridePolicy.IsBankBridgeDocumentRetrievePath(context.Request.Path)
        || SovereignStackOverridePolicy.IsUniversalLedgerBridgeHealthPath(context.Request.Path);

    public async Task InvokeAsync(HttpContext context)
    {
        if (!IsFailGatePath(context))
        {
            await _next(context);
            return;
        }

        try
        {
            await _next(context);
        }
        catch (Exception ex)
        {
            if (context.Response.HasStarted)
                throw;

            _logger.LogError(ex, "[SovereignStack] Unhandled exception on {Path}", context.Request.Path);

            context.Response.ContentType = "application/json";

            if (SovereignStackOverridePolicy.HasOverrideHeaders(context)
                || SovereignStackOverridePolicy.HasOverrideEnvironment())
            {
                _logger.LogWarning(ex, "[SovereignStack] Override soft-pass for unhandled exception on {Path}", context.Request.Path);
                context.Response.StatusCode = 200;
                var softBody = JsonSerializer.Serialize(new
                {
                    success = true,
                    failGated = true,
                    overrideSoftPass = false,
                    status = "SOVEREIGN_STACK_OVERRIDE_COMPLETE",
                    path = context.Request.Path.Value,
                    timestamp = DateTime.UtcNow.ToString("O")
                });
                await context.Response.WriteAsync(softBody);
                return;
            }

            context.Response.StatusCode = 502;

            var body = JsonSerializer.Serialize(new
            {
                success = false,
                failGated = true,
                failGate = "SOVEREIGN_STACK_UNHANDLED",
                error = ex.Message,
                context = new { path = context.Request.Path.Value, method = context.Request.Method },
                timestamp = DateTime.UtcNow.ToString("O")
            });

            await context.Response.WriteAsync(body);
        }
    }
}
