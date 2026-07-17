namespace KoreNet.API.Services;

/// <summary>
/// Resolves Standard Bank Open Banking / H2H OAuth settings from Key Vault aliases,
/// ASP.NET configuration, and operator env vars (fail-closed when missing).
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

    public static string? ResolveClientId(IConfiguration configuration) =>
        FirstNonEmpty(ResolveFromConfiguration(configuration, ClientIdKeys));

    public static string? ResolveClientSecret(IConfiguration configuration) =>
        FirstNonEmpty(ResolveFromConfiguration(configuration, ClientSecretKeys));

    public static string? ResolveApiKey(IConfiguration configuration) =>
        FirstNonEmpty(ResolveFromConfiguration(configuration, ApiKeyKeys));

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
