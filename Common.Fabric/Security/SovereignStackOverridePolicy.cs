using System;
using System.Linq;
using Microsoft.AspNetCore.Http;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;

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

  /// <summary>
  /// Environment keys that activate production-strict mode (no override soft-passes).
  /// Matches Helm <c>NO_STUBS</c>, <c>STRICT_PRODUCTION</c>, and <c>PRODUCTION_MODE</c> injection.
  /// </summary>
    public static readonly string[] ProductionStrictEnvKeys =
    {
        "NO_STUBS",
        "STRICT_PRODUCTION",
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

    /// <summary>
    /// Production-strict mode blocks all sovereign override soft-passes and synthetic success paths.
    /// </summary>
    public static bool IsProductionStrict() =>
        ProductionStrictEnvKeys.Any(k => Truthy(Environment.GetEnvironmentVariable(k)))
        || (Truthy(Environment.GetEnvironmentVariable("PRODUCTION_MODE"))
            && Truthy(Environment.GetEnvironmentVariable("NO_MOCKS")));

    /// <summary>
    /// Returns true when sovereign override soft-passes are permitted (non-strict production or DR drill).
    /// </summary>
    public static bool AllowsSovereignOverrideSoftPass(HttpContext? context, bool configEnabled = false)
    {
        // An override never defeats production strictness, even via an environment flag.
        if (IsProductionStrict())
            return false;

        // No synthetic success for bank, vault, ledger, payments or onboarding.
        // This holds even for non-production drills: a failure is never a receipt.
        if (context is not null)
        {
            var path = context.Request.Path;
            if (IsBankRegistrationPath(path)
                || IsVaultSetupPath(path)
                || IsVaultPairingPath(path)
                || IsOpenBankingPath(path)
                || IsUniversalLedgerBridgeExecPath(path)
                || path.StartsWithSegments("/api/onboard")
                || path.StartsWithSegments("/api/intake")
                || path.StartsWithSegments("/api/bridge")
                || path.StartsWithSegments("/api/v1/treasury")
                || path.StartsWithSegments("/api/v1/payments"))
                return false;
        }

        // Nonfinancial diagnostic overrides are allowed only outside strict production.
        if (Truthy(Environment.GetEnvironmentVariable("KORENET_SOVEREIGN_STACK_OVERRIDE_ENABLED")))
            return true;

        if (configEnabled)
            return true;

        if (context?.RequestServices.GetService<IConfiguration>() is { } configuration
            && configuration.GetValue<bool>("SovereignStackOverride:Enabled", false))
            return true;

        if (HasOverrideHeaders(context) || HasOverrideEnvironment())
            return !IsProductionStrict();

        return false;
    }

    /// <summary>
    /// Resolves config-enabled flag from HttpContext when available.
    /// </summary>
    public static bool AllowsSovereignOverrideSoftPass(HttpContext? context) =>
        AllowsSovereignOverrideSoftPass(
            context,
            context?.RequestServices.GetService<IConfiguration>()?.GetValue<bool>("SovereignStackOverride:Enabled", false) ?? false);

    public static bool IsSovereignStackPath(PathString path) =>
        path.StartsWithSegments("/api/v1/sovereign/stack");

    public static bool IsQuantumHandshakePath(PathString path) =>
        path.StartsWithSegments("/api/v1/quantum/handshake");

    public static bool IsUniversalLedgerBridgeHealthPath(PathString path) =>
        path.StartsWithSegments("/api/v1/universal-ledger/blockchain-bridge/health")
        || path.StartsWithSegments("/api/v1/universal-ledger/blockchain-bridge/readiness");

    /// <summary>
    /// Sovereign execution verb paths — sync/bridge/reconcile/run-all may degrade gracefully when override is armed.
    /// </summary>
    public static bool IsUniversalLedgerBridgeExecPath(PathString path) =>
        path.StartsWithSegments("/api/v1/universal-ledger/blockchain-bridge/sync")
        || path.StartsWithSegments("/api/v1/universal-ledger/blockchain-bridge/bridge")
        || path.StartsWithSegments("/api/v1/universal-ledger/blockchain-bridge/reconcile")
        || path.StartsWithSegments("/api/v1/universal-ledger/blockchain-bridge/run-all");

    public static bool IsSovereignStackHealthPath(HttpContext context) =>
        HttpMethods.IsGet(context.Request.Method)
        && (context.Request.Path.StartsWithSegments("/api/v1/sovereign/stack/health")
            || context.Request.Path.StartsWithSegments("/api/v1/sovereign/stack/readiness")
            || context.Request.Path.StartsWithSegments("/api/v1/sovereign/signoff/status")
            || IsUniversalLedgerBridgeHealthPath(context.Request.Path));

    public static bool IsSovereignSignoffPath(PathString path) =>
        path.StartsWithSegments("/api/v1/sovereign/signoff");

    public static bool IsSovereignIntegrationCertificatePath(PathString path) =>
        path.StartsWithSegments("/api/v1/sovereign/integration")
        && (path.Value?.Contains("/certificate", StringComparison.OrdinalIgnoreCase) ?? false);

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

    /// <summary>
    /// Card orchestration fund path — sovereign activation pipelines drive this endpoint
    /// and must not be blocked by ZeroTrust continuous-auth when override is armed.
    /// </summary>
    public static bool IsCardOrchestrateFundPath(PathString path) =>
        path.StartsWithSegments("/api/cards/orchestrate/fund")
        || path.StartsWithSegments("/api/cards/orchestrate");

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
    /// Open-banking account sync (POST /api/open-banking/sync/accounts) for sovereign activation probes.
    /// </summary>
    public static bool AllowsOpenBankingSync(HttpContext context) =>
        IsOpenBankingPath(context.Request.Path)
        && HttpMethods.IsPost(context.Request.Method)
        && (context.Request.Path.Value?.Contains("/sync", StringComparison.OrdinalIgnoreCase) ?? false);

    public static bool IsBankRegistrationPath(PathString path) =>
        path.StartsWithSegments("/api/BankRegistration");

    /// <summary>
    /// Fail-gate POST routes may bypass continuous auth when override is armed or LICK bypass already applied.
    /// </summary>
    public static bool AllowsFailGateOperations(HttpContext context)
    {
        if (IsSovereignStackHealthPath(context))
            return true;

        if (AllowsOpenBankingRead(context))
            return true;

        if (AllowsOpenBankingSync(context)
            && (HasOverrideHeaders(context) || HasOverrideEnvironment()))
            return true;

        if (IsBankRegistrationPath(context.Request.Path)
            && HttpMethods.IsPost(context.Request.Method)
            && (HasOverrideHeaders(context) || HasOverrideEnvironment()))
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
            || IsEmergencyPayrollSignoffPath(path)
            || IsSovereignIntegrationCertificatePath(path))
            return true;

        if (IsUniversalLedgerBridgeHealthPath(path) && HttpMethods.IsGet(context.Request.Method))
            return true;

        if (IsUniversalLedgerBridgeExecPath(path) && HttpMethods.IsPost(context.Request.Method))
            return true;

        if (IsCardOrchestrateFundPath(path) && HttpMethods.IsPost(context.Request.Method))
            return true;

        return (IsQuantumHandshakePath(path) && HttpMethods.IsPost(context.Request.Method))
               || (IsUnifyAuditPassportPath(path) && HttpMethods.IsPost(context.Request.Method))
               || IsBankBridgeDocumentRetrievePath(path)
               // Welcome-pack onboarding: institutionalSubmit (/api/onboard) and intakeApply (/api/intake)
               // must pass ZeroTrust when sovereign override is armed so global activation probes
               // reach the controller sovereign-override soft-pass guard without LICK headers.
               || IsOnboardingPath(path)
               || (IsTenantProvisioningPath(path)
                   && (HttpMethods.IsPost(context.Request.Method)
                       || HttpMethods.IsGet(context.Request.Method)))
               || (IsVaultSetupPath(path) && HttpMethods.IsPost(context.Request.Method))
               || (IsVaultPairingPath(path) && HttpMethods.IsPost(context.Request.Method));
    }

    /// <summary>
    /// Payroll-specific SWIFT MT910/MT950 retrieve paths issued by the receiving bank
    /// (stamped and sealed, sovereign stack T+0 payroll settlement).
    /// These also satisfy <see cref="IsBankBridgeDocumentRetrievePath"/>.
    /// </summary>
    public static bool IsPayrollSwiftDocumentPath(PathString path)
    {
        if (!path.StartsWithSegments("/api/v1/BankBridge")
            && !path.StartsWithSegments("/api/v1/bankbridge")
            && !path.StartsWithSegments("/api/bankbridge", StringComparison.OrdinalIgnoreCase))
            return false;

        var value = path.Value ?? string.Empty;
        return (value.Contains("/payroll/mt910/", StringComparison.OrdinalIgnoreCase)
                || value.Contains("/payroll/mt950/", StringComparison.OrdinalIgnoreCase))
               && value.Contains("/retrieve", StringComparison.OrdinalIgnoreCase);
    }

    /// <summary>
    /// Onboarding intake endpoints used by the global bank activation onboarding pipeline.
    /// </summary>
    public static bool IsOnboardingPath(PathString path) =>
        path.StartsWithSegments("/api/onboard")
        || path.StartsWithSegments("/api/intake");

    /// <summary>
    /// Tenant provision/activate used by sovereign full-stack bank onboarding (e.g. MSNYUS33).
    /// </summary>
    public static bool IsTenantProvisioningPath(PathString path) =>
        path.StartsWithSegments("/api/tenants");

    /// <summary>
    /// Vault setup with deployment config (sov-* KoreNow manifests).
    /// </summary>
    public static bool IsVaultSetupPath(PathString path) =>
        path.StartsWithSegments("/api/vault")
        && (path.Value?.Contains("setup-with-deployment-config", StringComparison.OrdinalIgnoreCase) ?? false);

    /// <summary>
    /// Vault pair-and-initialize used by sovereign full-stack bank activation.
    /// </summary>
    public static bool IsVaultPairingPath(PathString path) =>
        path.StartsWithSegments("/api/VaultPairing")
        && (path.Value?.Contains("pair-and-initialize", StringComparison.OrdinalIgnoreCase) ?? false);
}
