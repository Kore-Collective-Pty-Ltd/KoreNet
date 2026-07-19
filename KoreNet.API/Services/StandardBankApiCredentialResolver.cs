namespace KoreNet.API.Services;

/// <summary>
/// Standard Bank rail environment. All rails are fail-closed and require the
/// Standard Bank tenant's credentials to be captured before they operate.
/// </summary>
public enum StandardBankRail
{
    /// <summary>Live production tenant rail (standardbank.bank.korenet.cloud).</summary>
    Production = 0,

    /// <summary>Sandbox / integration tenant rail (sandbox.standardbank.bank.korenet.cloud).</summary>
    Sandbox = 1,

    /// <summary>Host-to-Host (ISO 20022 / SWIFT) payment rail, exposed on the tenant (standardbank.bank.korenet.cloud/api/v1/standardbank/h2h).</summary>
    H2H = 2,
}

/// <summary>
/// Resolves Standard Bank Open Banking / H2H OAuth settings from Key Vault aliases,
/// ASP.NET configuration, and operator env vars (fail-closed when missing).
/// Rail-aware: the <see cref="StandardBankRail.Production"/> and
/// <see cref="StandardBankRail.Sandbox"/> rails resolve from independent
/// credential sets so each rail must have its own captured credentials.
/// </summary>
public static class StandardBankApiCredentialResolver
{
    private static readonly string[] ClientIdKeys =
    [
        "StandardBankApi:ClientId",
        "StandardBankApi__ClientId",
        "STANDARD_BANK_CLIENT_ID",
        "STANDARDBANK-CLIENT-ID",
        "bank-standardbank-client-id",
        "STANDARDBANK-API-KEY",
    ];

    private static readonly string[] ClientSecretKeys =
    [
        "StandardBankApi:ClientSecret",
        "StandardBankApi__ClientSecret",
        "STANDARD_BANK_CLIENT_SECRET",
        "STANDARDBANK-CLIENT-SECRET",
        "bank-standardbank-client-secret",
        "STANDARDBANK-API-SECRET",
    ];

    private static readonly string[] ApiKeyKeys =
    [
        "StandardBankApi:ApiKey",
        "StandardBankApi__ApiKey",
        "STANDARD_BANK_API_KEY",
        "STANDARDBANK-API-KEY",
    ];

    private static readonly string[] BaseUrlKeys =
    [
        "StandardBankApi:BaseUrl",
        "StandardBankApi__BaseUrl",
        "STANDARD_BANK_API_BASE",
        "STANDARDBANK-API-BASE-URL",
        "bank-standardbank-base-url",
    ];

    private static readonly string[] EdgeBaseUrlKeys =
    [
        "StandardBankApi:EdgeBaseUrl",
        "StandardBankApi__EdgeBaseUrl",
        "STANDARD_BANK_EDGE_BASE_URL",
        "KORENET_STANDARDBANK_EDGE_BASE_URL",
    ];

    private static readonly string[] AuthUrlKeys =
    [
        "StandardBankApi:AuthUrl",
        "StandardBankApi__AuthUrl",
        "STANDARD_BANK_AUTH_URL",
    ];

    // --- Sandbox rail credential sets (independent from production) ---

    private static readonly string[] SandboxClientIdKeys =
    [
        "StandardBankApi:Sandbox:ClientId",
        "StandardBankApi__Sandbox__ClientId",
        "STANDARD_BANK_SANDBOX_CLIENT_ID",
        "STANDARD-BANK-SANDBOX-CLIENT-ID",
        "STANDARDBANK-SANDBOX-CLIENT-ID",
        "bank-standardbank-sandbox-client-id",
    ];

    private static readonly string[] SandboxClientSecretKeys =
    [
        "StandardBankApi:Sandbox:ClientSecret",
        "StandardBankApi__Sandbox__ClientSecret",
        "STANDARD_BANK_SANDBOX_CLIENT_SECRET",
        "STANDARD-BANK-SANDBOX-CLIENT-SECRET",
        "STANDARDBANK-SANDBOX-CLIENT-SECRET",
        "bank-standardbank-sandbox-client-secret",
    ];

    private static readonly string[] SandboxApiKeyKeys =
    [
        "StandardBankApi:Sandbox:ApiKey",
        "StandardBankApi__Sandbox__ApiKey",
        "STANDARD_BANK_SANDBOX_API_KEY",
        "STANDARD-BANK-SANDBOX-API-KEY",
        "STANDARDBANK-SANDBOX-API-KEY",
    ];

    private static readonly string[] SandboxBaseUrlKeys =
    [
        "StandardBankApi:Sandbox:BaseUrl",
        "StandardBankApi__Sandbox__BaseUrl",
        "STANDARD_BANK_SANDBOX_API_BASE",
        "STANDARD-BANK-SANDBOX-API-BASE-URL",
        "STANDARDBANK-SANDBOX-API-BASE-URL",
        "bank-standardbank-sandbox-base-url",
    ];

    private const string SandboxEdgeDefault = "https://sandbox.standardbank.bank.korenet.cloud";

    // --- H2H rail credential sets (independent; ISO 20022 / SWIFT payment rail) ---

    private static readonly string[] H2HClientIdKeys =
    [
        "StandardBankApi:H2H:ClientId",
        "StandardBankApi__H2H__ClientId",
        "STANDARD_BANK_H2H_CLIENT_ID",
        "STANDARD-BANK-H2H-CLIENT-ID",
        "STANDARDBANK-H2H-CLIENT-ID",
        "bank-standardbank-h2h-client-id",
    ];

    private static readonly string[] H2HClientSecretKeys =
    [
        "StandardBankApi:H2H:ClientSecret",
        "StandardBankApi__H2H__ClientSecret",
        "STANDARD_BANK_H2H_CLIENT_SECRET",
        "STANDARD-BANK-H2H-CLIENT-SECRET",
        "STANDARDBANK-H2H-CLIENT-SECRET",
        "bank-standardbank-h2h-client-secret",
    ];

    private static readonly string[] H2HApiKeyKeys =
    [
        "StandardBankApi:H2H:ApiKey",
        "StandardBankApi__H2H__ApiKey",
        "STANDARD_BANK_H2H_API_KEY",
        "STANDARD-BANK-H2H-API-KEY",
        "STANDARDBANK-H2H-API-KEY",
    ];

    private static readonly string[] H2HBaseUrlKeys =
    [
        "StandardBankApi:H2H:BaseUrl",
        "StandardBankApi__H2H__BaseUrl",
        "STANDARD_BANK_H2H_API_BASE",
        "STANDARD-BANK-H2H-API-BASE-URL",
        "STANDARDBANK-H2H-API-BASE-URL",
        "bank-standardbank-h2h-base-url",
    ];

    private const string H2HTenantDefault = "https://standardbank.bank.korenet.cloud";

    public static string? ResolveClientId(IConfiguration configuration) =>
        FirstNonEmpty(ResolveFromConfiguration(configuration, ClientIdKeys));

    public static string? ResolveClientSecret(IConfiguration configuration) =>
        FirstNonEmpty(ResolveFromConfiguration(configuration, ClientSecretKeys));

    public static string? ResolveApiKey(IConfiguration configuration) =>
        FirstNonEmpty(ResolveFromConfiguration(configuration, ApiKeyKeys));

    // --- Rail-aware resolution ---

    public static string? ResolveClientId(IConfiguration configuration, StandardBankRail rail) =>
        rail switch
        {
            StandardBankRail.Sandbox => FirstNonEmpty(ResolveFromConfiguration(configuration, SandboxClientIdKeys)),
            StandardBankRail.H2H => FirstNonEmpty(ResolveFromConfiguration(configuration, H2HClientIdKeys)),
            _ => ResolveClientId(configuration),
        };

    public static string? ResolveClientSecret(IConfiguration configuration, StandardBankRail rail) =>
        rail switch
        {
            StandardBankRail.Sandbox => FirstNonEmpty(ResolveFromConfiguration(configuration, SandboxClientSecretKeys)),
            StandardBankRail.H2H => FirstNonEmpty(ResolveFromConfiguration(configuration, H2HClientSecretKeys)),
            _ => ResolveClientSecret(configuration),
        };

    public static string? ResolveApiKey(IConfiguration configuration, StandardBankRail rail) =>
        rail switch
        {
            StandardBankRail.Sandbox => FirstNonEmpty(ResolveFromConfiguration(configuration, SandboxApiKeyKeys)),
            StandardBankRail.H2H => FirstNonEmpty(ResolveFromConfiguration(configuration, H2HApiKeyKeys)),
            _ => ResolveApiKey(configuration),
        };

    public static string ResolveBaseUrl(IConfiguration configuration, StandardBankRail rail)
    {
        return rail switch
        {
            StandardBankRail.Sandbox =>
                FirstNonEmpty(ResolveFromConfiguration(configuration, SandboxBaseUrlKeys)) ?? SandboxEdgeDefault,
            StandardBankRail.H2H =>
                FirstNonEmpty(ResolveFromConfiguration(configuration, H2HBaseUrlKeys)) ?? H2HTenantDefault,
            _ => ResolveBaseUrl(configuration),
        };
    }

    public static string ResolveBaseUrl(IConfiguration configuration)
    {
        if (RequiresSovereignStackPath(configuration))
        {
            return FirstNonEmpty(ResolveFromConfiguration(configuration, EdgeBaseUrlKeys))
                ?? "https://standardbank.edge.korenet.cloud";
        }

        return FirstNonEmpty(ResolveFromConfiguration(configuration, BaseUrlKeys))
            ?? "https://api.standardbank.co.za/open-banking/v3.1";
    }

    public static string ResolveAuthUrl(IConfiguration configuration) =>
        FirstNonEmpty(ResolveFromConfiguration(configuration, AuthUrlKeys))
        ?? "https://identity.standardbank.co.za/oauth2/token";

    public static bool RequiresSovereignStackPath(IConfiguration configuration) =>
        Truthy(configuration["StandardBankApi:UseSovereignStack"])
        || Truthy(configuration["FOURONE7_REQUIRE_SOVEREIGN_STACK"])
        || Truthy(Environment.GetEnvironmentVariable("FOURONE7_REQUIRE_SOVEREIGN_STACK"))
        || Truthy(Environment.GetEnvironmentVariable("StandardBankApi__UseSovereignStack"));

    public static void EnsureOAuthConfigured(IConfiguration configuration)
    {
        if (!string.IsNullOrWhiteSpace(ResolveClientId(configuration))
            && !string.IsNullOrWhiteSpace(ResolveClientSecret(configuration))
            && !string.IsNullOrWhiteSpace(ResolveApiKey(configuration)))
        {
            return;
        }

        throw new InvalidOperationException(
            "Standard Bank OAuth credentials are not configured. Mount sovereign-stack secrets "
            + "(STANDARD_BANK_CLIENT_ID / STANDARD_BANK_CLIENT_SECRET / STANDARD_BANK_API_KEY "
            + "or bank-standardbank-* Key Vault aliases).");
    }

    /// <summary>
    /// Fail-closed guard for a specific rail. Each rail (sandbox and production)
    /// must have its own captured Standard Bank credentials before it operates.
    /// </summary>
    public static void EnsureOAuthConfigured(IConfiguration configuration, StandardBankRail rail)
    {
        if (!string.IsNullOrWhiteSpace(ResolveClientId(configuration, rail))
            && !string.IsNullOrWhiteSpace(ResolveClientSecret(configuration, rail))
            && !string.IsNullOrWhiteSpace(ResolveApiKey(configuration, rail)))
        {
            return;
        }

        var railName = rail.ToString().ToLowerInvariant();
        throw new InvalidOperationException(
            $"Standard Bank {railName} rail credentials are not captured. Capture them via "
            + $"POST /api/v1/standardbank/h2h/credentials (rail={railName}) with the confirmation "
            + "phrase, or mount the corresponding Key Vault aliases in koreconfigsa "
            + $"({AliasPrefix(rail)}-CLIENT-ID / -CLIENT-SECRET / -API-KEY).");
    }

    /// <summary>Key Vault alias prefix for a rail's captured credentials.</summary>
    public static string AliasPrefix(StandardBankRail rail) =>
        rail switch
        {
            StandardBankRail.Sandbox => "STANDARD-BANK-SANDBOX",
            StandardBankRail.H2H => "STANDARD-BANK-H2H",
            _ => "STANDARD-BANK",
        };

    /// <summary>True only when ALL three rails have their credentials captured.</summary>
    public static bool AllRailsConfigured(IConfiguration configuration) =>
        IsRailConfigured(configuration, StandardBankRail.Production)
        && IsRailConfigured(configuration, StandardBankRail.Sandbox)
        && IsRailConfigured(configuration, StandardBankRail.H2H);

    /// <summary>True only when BOTH tenant rails (production + sandbox) have their credentials captured.</summary>
    public static bool BothRailsConfigured(IConfiguration configuration) =>
        IsRailConfigured(configuration, StandardBankRail.Production)
        && IsRailConfigured(configuration, StandardBankRail.Sandbox);

    public static bool IsRailConfigured(IConfiguration configuration, StandardBankRail rail) =>
        !string.IsNullOrWhiteSpace(ResolveClientId(configuration, rail))
        && !string.IsNullOrWhiteSpace(ResolveClientSecret(configuration, rail))
        && !string.IsNullOrWhiteSpace(ResolveApiKey(configuration, rail));

    private static string? FirstNonEmpty(IEnumerable<string?> values)
    {
        foreach (var value in values)
        {
            if (!string.IsNullOrWhiteSpace(value))
            {
                return value.Trim();
            }
        }

        return null;
    }

    private static IEnumerable<string?> ResolveFromConfiguration(IConfiguration configuration, string[] keys)
    {
        foreach (var key in keys)
        {
            yield return configuration[key];
            yield return Environment.GetEnvironmentVariable(key.Replace(":", "__"));
            yield return Environment.GetEnvironmentVariable(key);
        }
    }

    private static bool Truthy(string? raw) =>
        raw is "1" or "true" or "TRUE" or "yes" or "on";
}
