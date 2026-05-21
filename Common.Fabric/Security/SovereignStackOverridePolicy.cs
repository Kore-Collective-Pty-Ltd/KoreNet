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

    public static bool IsUniversalLedgerBridgeHealthPath(PathString path) =>
        path.StartsWithSegments("/api/v1/universal-ledger/blockchain-bridge/health")
        || path.StartsWithSegments("/api/v1/universal-ledger/blockchain-bridge/readiness");

    public static bool IsSovereignStackHealthPath(HttpContext context) =>
        HttpMethods.IsGet(context.Request.Method)
        && (context.Request.Path.StartsWithSegments("/api/v1/sovereign/stack/health")
            || context.Request.Path.StartsWithSegments("/api/v1/sovereign/stack/readiness")
            || context.Request.Path.StartsWithSegments("/api/v1/sovereign/signoff/status")
            || IsUniversalLedgerBridgeHealthPath(context.Request.Path));

    public static bool IsSovereignSignoffPath(PathString path) =>
        path.StartsWithSegments("/api/v1/sovereign/signoff");

    public static bool IsEmergencyPayrollSignoffPath(PathString path)
    {
        if (!path.StartsWithSegments("/api/v1/sovereign/emergency-payroll"))
            return false;

        var value = path.Value ?? string.Empty;
        return value.Contains("/signoff", StringComparison.OrdinalIgnoreCase)
               || value.Contains("/signoff-batch", StringComparison.OrdinalIgnoreCase);
    }

    public static bool IsUnifyAuditPassportPath(PathString path) =>
        path.StartsWithSegments("/api/Unify/audit-passport");

    public static bool IsBankBridgeDocumentRetrievePath(PathString path)
    {
        if (!path.StartsWithSegments("/api/v1/BankBridge")
            && !path.StartsWithSegments("/api/v1/bankbridge")
            && !path.StartsWithSegments("/api/bankbridge", StringComparison.OrdinalIgnoreCase))
            return false;

        var value = path.Value ?? string.Empty;
        return value.Contains("/retrieve", StringComparison.OrdinalIgnoreCase);
    }

    /// <summary>
    /// Read-only BankBridge account details (CoreLedger + vault merge) for orchestration probes.
    /// </summary>
    public static bool IsBankBridgeAccountDetailsReadPath(HttpContext context) =>
        HttpMethods.IsGet(context.Request.Method)
        && (context.Request.Path.StartsWithSegments("/api/v1/BankBridge")
            || context.Request.Path.StartsWithSegments("/api/v1/bankbridge")
            || context.Request.Path.StartsWithSegments("/api/bankbridge", StringComparison.OrdinalIgnoreCase))
        && (context.Request.Path.Value?.Contains("/accounts/", StringComparison.OrdinalIgnoreCase) ?? false)
        && (context.Request.Path.Value?.EndsWith("/details", StringComparison.OrdinalIgnoreCase) ?? false);

    public static bool IsOpenBankingPath(PathString path) =>
        path.StartsWithSegments("/api/v1/open-banking")
        || path.StartsWithSegments("/api/open-banking");

    /// <summary>
    /// Read-only open-banking institution account discovery (e.g. SBZAZAJJ) is a fail-gate GET;
    /// it must not require global sovereign override env or LICK for external orchestration probes.
    /// </summary>
    public static bool AllowsOpenBankingRead(HttpContext context) =>
        IsOpenBankingPath(context.Request.Path) && HttpMethods.IsGet(context.Request.Method);

    /// <summary>
    /// Fail-gate POST routes may bypass continuous auth when override is armed or LICK bypass already applied.
    /// </summary>
    public static bool AllowsFailGateOperations(HttpContext context)
    {
        if (IsSovereignStackHealthPath(context))
            return true;

        if (AllowsOpenBankingRead(context))
            return true;

        if (IsBankBridgeAccountDetailsReadPath(context))
            return true;

        if (context.Items.TryGetValue("LICKBypassed", out var lickBypass)
            && lickBypass is true
            && IsSovereignStackPath(context.Request.Path))
            return true;

        if (!HasOverrideHeaders(context) && !HasOverrideEnvironment())
            return false;

        var path = context.Request.Path;
        if (IsSovereignStackPath(path)
            || IsSovereignSignoffPath(path)
            || IsEmergencyPayrollSignoffPath(path))
            return true;

        if (IsUniversalLedgerBridgeHealthPath(path) && HttpMethods.IsGet(context.Request.Method))
            return true;

        return (IsQuantumHandshakePath(path) && HttpMethods.IsPost(context.Request.Method))
               || (IsUnifyAuditPassportPath(path) && HttpMethods.IsPost(context.Request.Method))
               || IsBankBridgeDocumentRetrievePath(path);
    }
}
