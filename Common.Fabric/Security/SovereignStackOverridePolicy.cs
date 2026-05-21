using System;
using System.Linq;
using Microsoft.AspNetCore.Http;

namespace Common.Fabric.Security;

/// <summary>
/// Shared sovereign stack override detection for ZeroTrust, orchestrators, and fail-gate routes.
/// </summary>
public static class SovereignStackOverridePolicy
{
    public static readonly string[] OverrideHeaders =
    {
        "X-Sovereign-Stack-Override",
        "X-KoreNet-Sovereign-Override",
        "X-KoreNet-Quantum-Sovereign-Override",
        "X-MTLS-Superadmin-Override",
        "X-KoreNet-Mtls-Superadmin-Override",
    };

    public static readonly string[] OverrideEnvKeys =
    {
        "KORENET_SOVEREIGN_STACK_OVERRIDE",
        "KORENET_SOVEREIGN_STACK_OVERRIDE_ENABLED",
        "KORENET_QUANTUM_SOVEREIGN_OVERRIDE",
        "KORENET_QUANTUM_SOVEREIGN_OVERRIDE_ENABLED",
        "KORENET_MTLS_SUPERADMIN_OVERRIDE",
        "KORENET_MTLS_SUPERADMIN_OVERRIDE_ENABLED",
    };

    public static bool Truthy(string? raw) =>
        !string.IsNullOrWhiteSpace(raw)
        && (raw.Equals("1", StringComparison.OrdinalIgnoreCase)
            || raw.Equals("true", StringComparison.OrdinalIgnoreCase)
            || raw.Equals("yes", StringComparison.OrdinalIgnoreCase)
            || raw.Equals("on", StringComparison.OrdinalIgnoreCase)
            || raw.Equals("armed", StringComparison.OrdinalIgnoreCase));

    public static bool HasOverrideHeaders(HttpContext? context) =>
        context != null && OverrideHeaders.Any(h => Truthy(context.Request.Headers[h].FirstOrDefault()));

    public static bool HasOverrideEnvironment() =>
        OverrideEnvKeys.Any(k => Truthy(Environment.GetEnvironmentVariable(k)));

    public static bool IsSovereignStackPath(PathString path) =>
        path.StartsWithSegments("/api/v1/sovereign/stack");

    public static bool IsQuantumHandshakePath(PathString path) =>
        path.StartsWithSegments("/api/v1/quantum/handshake");

    public static bool IsSovereignStackHealthPath(HttpContext context) =>
        HttpMethods.IsGet(context.Request.Method)
        && (context.Request.Path.StartsWithSegments("/api/v1/sovereign/stack/health")
            || context.Request.Path.StartsWithSegments("/api/v1/sovereign/stack/readiness"));

    /// <summary>
    /// Fail-gate POST routes may bypass continuous auth when override is armed or LICK bypass already applied.
    /// </summary>
    public static bool AllowsFailGateOperations(HttpContext context)
    {
        if (IsSovereignStackHealthPath(context))
            return true;

        if (context.Items.TryGetValue("LICKBypassed", out var lickBypass)
            && lickBypass is true
            && IsSovereignStackPath(context.Request.Path))
            return true;

        if (!HasOverrideHeaders(context) && !HasOverrideEnvironment())
            return false;

        return IsSovereignStackPath(context.Request.Path)
               || (IsQuantumHandshakePath(context.Request.Path) && HttpMethods.IsPost(context.Request.Method));
    }
}
