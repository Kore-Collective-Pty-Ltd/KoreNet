using Microsoft.AspNetCore.Http;

namespace KoreNet.API.Infrastructure;

/// <summary>
/// Unified-gateway deploy/ingress health probes that must return HTTP 200 stubs,
/// not ProductionOperationalGuard dependency checks or FastAPI upstream forwarding.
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
        || path.Equals("/api/v1/health", StringComparison.OrdinalIgnoreCase)
        || path.Equals("/api/health", StringComparison.OrdinalIgnoreCase)
        || path.Equals("/api/v1/readiness", StringComparison.OrdinalIgnoreCase);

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

        return "UnifiedGateway";
    }

    public static async Task WriteHealthyStubAsync(HttpContext context)
    {
        var path = context.Request.Path.Value ?? string.Empty;
        var service = ResolveServiceName(path);
        var isReadiness = path.EndsWith("/readiness", StringComparison.OrdinalIgnoreCase);

        context.Response.StatusCode = StatusCodes.Status200OK;
        context.Response.ContentType = "application/json; charset=utf-8";
        await context.Response.WriteAsJsonAsync(new
        {
            success = true,
            ready = true,
            healthy = true,
            service,
            status = "healthy",
            mode = "dotnet-primary",
            probe = isReadiness ? "readiness" : "health",
            timestamp = DateTime.UtcNow
        });
    }
}
