using KoreNet.API.Services;
using Microsoft.AspNetCore.Http;
using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.API.Infrastructure;

/// <summary>
/// Unified-gateway compat health/readiness probes — live dependency checks only (no synthetic 200 stubs).
/// </summary>
public static class UnifiedGatewayHealthProbePolicy
{
    public static bool IsProbe(HttpContext context) =>
        IsProbe(context.Request.Method, context.Request.Path);

    public static bool IsProbe(string method, PathString path) =>
        IsProbe(method, path.Value ?? string.Empty);

    public static bool IsProbe(string method, string path)
    {
        if (!HttpMethods.IsGet(method) && !HttpMethods.IsHead(method))
        {
            return false;
        }

        if (!path.EndsWith("/health", StringComparison.OrdinalIgnoreCase)
            && !path.EndsWith("/readiness", StringComparison.OrdinalIgnoreCase))
        {
            return false;
        }

        return IsCompatPath(path);
    }

    public static bool IsCompatPath(string path) =>
        path.StartsWith("/api/bank-documentation", StringComparison.OrdinalIgnoreCase)
        || path.StartsWith("/api/bankconnector", StringComparison.OrdinalIgnoreCase)
        || path.StartsWith("/api/bank-docs", StringComparison.OrdinalIgnoreCase)
        || path.StartsWith("/api/payments/v1", StringComparison.OrdinalIgnoreCase)
        || path.StartsWith("/api/swift/v1/messages", StringComparison.OrdinalIgnoreCase)
        || path.StartsWith("/api/accounts/v1", StringComparison.OrdinalIgnoreCase)
        || path.StartsWith("/api/onboard", StringComparison.OrdinalIgnoreCase)
        || path.StartsWith("/api/intake", StringComparison.OrdinalIgnoreCase)
        || path.StartsWith("/api/open-banking", StringComparison.OrdinalIgnoreCase)
        || path.StartsWith("/api/v1/open-banking", StringComparison.OrdinalIgnoreCase)
        || path.StartsWith("/api/v1/sovereign/stack", StringComparison.OrdinalIgnoreCase)
        || path.StartsWith("/api/v1/sovereign/ecosystem", StringComparison.OrdinalIgnoreCase)
        || path.StartsWith("/api/v1/vault-ecosystem", StringComparison.OrdinalIgnoreCase)
        || path.StartsWith("/api/v1/sa-topology", StringComparison.OrdinalIgnoreCase)
        || path.StartsWith("/api/v1/certification", StringComparison.OrdinalIgnoreCase)
        || path.StartsWith("/api/gbcc/ops", StringComparison.OrdinalIgnoreCase)
        || path.Equals("/api/v1/health", StringComparison.OrdinalIgnoreCase)
        || path.Equals("/api/health", StringComparison.OrdinalIgnoreCase)
        || path.Equals("/api/v1/readiness", StringComparison.OrdinalIgnoreCase);

    /// <summary>
    /// Health/readiness probes served by FastAPI upstream (not dotnet LiveDependencyHealthService).
    /// These paths bypass ZeroTrust but are excluded from <see cref="IsCompatPath"/> so the gateway
    /// forwards to FastAPI instead of returning dotnet-primary probe payloads.
    /// </summary>
    public static bool IsFastApiForwardedHealthPath(string path) =>
        (path.StartsWith("/api/unified", StringComparison.OrdinalIgnoreCase)
         || path.StartsWith("/api/bpm", StringComparison.OrdinalIgnoreCase)
         || path.StartsWith("/api/v1/bpm", StringComparison.OrdinalIgnoreCase))
        && (path.EndsWith("/health", StringComparison.OrdinalIgnoreCase)
            || path.EndsWith("/readiness", StringComparison.OrdinalIgnoreCase));

    public static bool IsFastApiForwardedHealthProbe(HttpContext context) =>
        (HttpMethods.IsGet(context.Request.Method) || HttpMethods.IsHead(context.Request.Method))
        && IsFastApiForwardedHealthPath(context.Request.Path.Value ?? string.Empty);

    public static string ResolveServiceName(string path)
    {
        if (path.StartsWith("/api/onboard/enhanced", StringComparison.OrdinalIgnoreCase))
            return "BankOnboardingEnhanced";
        if (path.StartsWith("/api/onboard", StringComparison.OrdinalIgnoreCase))
            return "BankOnboarding";
        if (path.StartsWith("/api/intake", StringComparison.OrdinalIgnoreCase))
            return "BankOnboarding";
        if (path.StartsWith("/api/open-banking", StringComparison.OrdinalIgnoreCase)
            || path.StartsWith("/api/v1/open-banking", StringComparison.OrdinalIgnoreCase))
            return "OpenBanking";
        if (path.StartsWith("/api/bankconnector", StringComparison.OrdinalIgnoreCase))
            return "BankConnector";
        if (path.StartsWith("/api/bank-documentation", StringComparison.OrdinalIgnoreCase)
            || path.StartsWith("/api/bank-docs", StringComparison.OrdinalIgnoreCase))
            return "BankDocumentation";
        if (path.StartsWith("/api/payments/v1", StringComparison.OrdinalIgnoreCase))
            return "PaymentDocumentation";
        if (path.StartsWith("/api/swift/v1/messages", StringComparison.OrdinalIgnoreCase))
            return "SwiftMessages";
        if (path.StartsWith("/api/accounts/v1", StringComparison.OrdinalIgnoreCase))
            return "Accounts";
        if (path.StartsWith("/api/v1/sovereign/stack", StringComparison.OrdinalIgnoreCase))
            return "SovereignGlobalStack";
        if (path.StartsWith("/api/v1/sovereign/ecosystem", StringComparison.OrdinalIgnoreCase))
            return "SovereignEcosystem";
        if (path.StartsWith("/api/v1/vault-ecosystem", StringComparison.OrdinalIgnoreCase))
            return "VaultEcosystem";
        if (path.StartsWith("/api/v1/sa-topology", StringComparison.OrdinalIgnoreCase))
            return "SaTopology";
        if (path.StartsWith("/api/v1/certification", StringComparison.OrdinalIgnoreCase))
            return "Certification";
        if (path.StartsWith("/api/gbcc/ops", StringComparison.OrdinalIgnoreCase))
            return "GBCCOpsDashboard";

        return "UnifiedGateway";
    }

    public static async Task WriteLiveProbeAsync(HttpContext context)
    {
        var path = context.Request.Path.Value ?? string.Empty;
        var service = ResolveServiceName(path);
        var isReadiness = path.EndsWith("/readiness", StringComparison.OrdinalIgnoreCase);

        try
        {
            await using var scope = context.RequestServices.CreateAsyncScope();
            var probe = scope.ServiceProvider.GetService<ILiveDependencyHealthService>();

            if (probe == null)
            {
                context.Response.StatusCode = StatusCodes.Status503ServiceUnavailable;
                context.Response.ContentType = "application/json; charset=utf-8";
                await context.Response.WriteAsJsonAsync(new
                {
                    success = false,
                    ready = false,
                    healthy = false,
                    service,
                    status = "unavailable",
                    error = "LIVE_HEALTH_PROBE_SERVICE_NOT_REGISTERED",
                    probe = isReadiness ? "readiness" : "health",
                    timestamp = DateTime.UtcNow
                });
                return;
            }

            var result = isReadiness
                ? await probe.ProbeReadinessAsync(service, context.RequestAborted)
                : await probe.ProbeHealthAsync(service, context.RequestAborted);

            context.Response.StatusCode = result.Healthy
                ? StatusCodes.Status200OK
                : StatusCodes.Status503ServiceUnavailable;
            context.Response.ContentType = "application/json; charset=utf-8";
            await context.Response.WriteAsJsonAsync(result.Payload);
        }
        catch (Exception ex)
        {
            context.Response.StatusCode = StatusCodes.Status503ServiceUnavailable;
            context.Response.ContentType = "application/json; charset=utf-8";
            await context.Response.WriteAsJsonAsync(new
            {
                success = false,
                ready = false,
                healthy = false,
                service,
                status = "unavailable",
                error = "LIVE_HEALTH_PROBE_FAILED",
                detail = ex.Message,
                probe = isReadiness ? "readiness" : "health",
                timestamp = DateTime.UtcNow
            });
        }
    }
}
