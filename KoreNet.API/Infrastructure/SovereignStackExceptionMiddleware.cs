using System.Text.Json;
using Common.Fabric.Security;
using Microsoft.AspNetCore.Http;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Infrastructure;

/// <summary>
/// Converts unhandled errors on sensitive sovereign routes into a non-success
/// failure envelope. Never treat a failed bank operation, onboarding, vault
/// setup or pairing as completed, regardless of any sovereign override toggle.
/// </summary>
public sealed class SovereignStackExceptionMiddleware
{
    private readonly RequestDelegate _next;
    private readonly ILogger<SovereignStackExceptionMiddleware> _logger;

    public SovereignStackExceptionMiddleware(
        RequestDelegate next,
        ILogger<SovereignStackExceptionMiddleware> logger)
    {
        _next = next;
        _logger = logger;
    }

    private static bool IsFailGatePath(HttpContext context) =>
        SovereignStackOverridePolicy.IsSovereignStackPath(context.Request.Path)
        || SovereignStackOverridePolicy.IsSovereignSignoffPath(context.Request.Path)
        || SovereignStackOverridePolicy.IsEmergencyPayrollSignoffPath(context.Request.Path)
        || SovereignStackOverridePolicy.IsSovereignIntegrationCertificatePath(context.Request.Path)
        || SovereignStackOverridePolicy.IsQuantumHandshakePath(context.Request.Path)
        || SovereignStackOverridePolicy.IsUnifyAuditPassportPath(context.Request.Path)
        || SovereignStackOverridePolicy.IsBankBridgeDocumentRetrievePath(context.Request.Path)
        || SovereignStackOverridePolicy.IsUniversalLedgerBridgeHealthPath(context.Request.Path)
        || SovereignStackOverridePolicy.IsUniversalLedgerBridgeExecPath(context.Request.Path)
        || SovereignStackOverridePolicy.IsBankRegistrationPath(context.Request.Path)
        || SovereignStackOverridePolicy.AllowsOpenBankingSync(context)
        || SovereignStackOverridePolicy.IsOpenBankingPath(context.Request.Path)
        || context.Request.Path.StartsWithSegments("/api/onboard")
        || context.Request.Path.StartsWithSegments("/api/intake")
        || SovereignStackOverridePolicy.IsVaultSetupPath(context.Request.Path)
        || SovereignStackOverridePolicy.IsVaultPairingPath(context.Request.Path);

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

            _logger.LogError(ex, "[SovereignStack] Operation failed closed on {Path}; correlationId={CorrelationId}",
                context.Request.Path, context.TraceIdentifier);

            context.Response.Clear();
            context.Response.StatusCode = StatusCodes.Status502BadGateway;
            context.Response.ContentType = "application/json";
            context.Response.Headers.CacheControl = "no-store";

            // Deliberately omit ex.Message: upstream exceptions can contain
            // credentials, account data and connector-specific internal state.
            await context.Response.WriteAsync(JsonSerializer.Serialize(new
            {
                success = false,
                failGated = true,
                failGate = "SOVEREIGN_STACK_UNHANDLED",
                error = "Operation could not be verified or completed.",
                correlationId = context.TraceIdentifier,
                stateChange = "UNKNOWN_RECONCILIATION_REQUIRED",
                externalConfirmationVerified = false,
                reconciliationRequired = true,
                timestamp = DateTimeOffset.UtcNow.ToString("O")
            }));
        }
    }
}
