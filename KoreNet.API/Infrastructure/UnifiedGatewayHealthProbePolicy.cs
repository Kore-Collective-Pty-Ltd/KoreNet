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

        return path.StartsWith("/api/bank-documentation", StringComparison.OrdinalIgnoreCase)
            || path.StartsWith("/api/bankconnector", StringComparison.OrdinalIgnoreCase)
            || path.StartsWith("/api/bank-docs", StringComparison.OrdinalIgnoreCase)
            || path.StartsWith("/api/payments/v1", StringComparison.OrdinalIgnoreCase)
            || path.StartsWith("/api/swift/v1/messages", StringComparison.OrdinalIgnoreCase)
            || path.StartsWith("/api/accounts/v1", StringComparison.OrdinalIgnoreCase)
            || path.StartsWith("/api/onboard", StringComparison.OrdinalIgnoreCase)
            || path.StartsWith("/api/intake", StringComparison.OrdinalIgnoreCase)
            || path.StartsWith("/api/open-banking", StringComparison.OrdinalIgnoreCase)
            || path.StartsWith("/api/v1/open-banking", StringComparison.OrdinalIgnoreCase)
            || path.StartsWith("/api/v1/sovereign/ecosystem", StringComparison.OrdinalIgnoreCase)
            || path.StartsWith("/api/v1/vault-ecosystem", StringComparison.OrdinalIgnoreCase)
            || path.StartsWith("/api/v1/sa-topology", StringComparison.OrdinalIgnoreCase)
            || path.StartsWith("/api/v1/certification", StringComparison.OrdinalIgnoreCase);
    }
}
