namespace KoreNet.API.Services;

/// <summary>
/// Resolves FNB Open Banking OAuth settings from sovereign-stack Key Vault aliases,
/// ASP.NET configuration, and standard operator env vars (fail-closed when missing).
/// </summary>
public static class FnbApiCredentialResolver
{
    private static readonly string[] ClientIdKeys =
    [
        "FnbApi:ClientId",
        "FnbApi__ClientId",
        "FNB_CLIENT_ID",
        "FNB-CLIENT-ID",
        "bank-fnb-client-id",
        "FNB-API-KEY",
    ];

    private static readonly string[] ClientSecretKeys =
    [
        "FnbApi:ClientSecret",
        "FnbApi__ClientSecret",
        "FNB_CLIENT_SECRET",
        "FNB-CLIENT-SECRET",
        "bank-fnb-client-secret",
        "FNB-API-SECRET",
    ];

    private static readonly string[] BaseUrlKeys =
    [
        "FnbApi:BaseUrl",
        "FnbApi__BaseUrl",
        "FNB_API_BASE",
        "FNB-API-BASE-URL",
        "bank-fnb-base-url",
    ];

    private static readonly string[] EdgeBaseUrlKeys =
    [
        "FnbApi:EdgeBaseUrl",
        "FnbApi__EdgeBaseUrl",
        "FNB_EDGE_BASE_URL",
        "KORENET_FNB_EDGE_BASE_URL",
    ];

    public static string? ResolveClientId(IConfiguration configuration) =>
        FirstNonEmpty(ResolveFromConfiguration(configuration, ClientIdKeys));

    public static string? ResolveClientSecret(IConfiguration configuration) =>
        FirstNonEmpty(ResolveFromConfiguration(configuration, ClientSecretKeys));

    public static string ResolveBaseUrl(IConfiguration configuration)
    {
        if (RequiresSovereignStackPath(configuration))
        {
            return FirstNonEmpty(ResolveFromConfiguration(configuration, EdgeBaseUrlKeys))
                ?? "https://fnb.edge.korenet.cloud";
        }

        return FirstNonEmpty(ResolveFromConfiguration(configuration, BaseUrlKeys))
            ?? "https://api.fnb.co.za";
    }

    public static bool RequiresSovereignStackPath(IConfiguration configuration) =>
        Truthy(configuration["FnbApi:UseSovereignStack"])
        || Truthy(configuration["FOURONE7_REQUIRE_SOVEREIGN_STACK"])
        || Truthy(Environment.GetEnvironmentVariable("FOURONE7_REQUIRE_SOVEREIGN_STACK"))
        || Truthy(Environment.GetEnvironmentVariable("FnbApi__UseSovereignStack"));

    public static void EnsureOAuthConfigured(IConfiguration configuration)
    {
        if (!string.IsNullOrWhiteSpace(ResolveClientId(configuration))
            && !string.IsNullOrWhiteSpace(ResolveClientSecret(configuration)))
        {
            return;
        }

        throw new InvalidOperationException(
            "FNB OAuth credentials are not configured. Mount sovereign-stack secrets "
            + "(FNB-CLIENT-ID / FNB-CLIENT-SECRET or bank-fnb-client-id / bank-fnb-client-secret "
            + "from koreconfigsa or kv-edge-fnb) as FnbApi__ClientId and FnbApi__ClientSecret.");
    }

    private static IEnumerable<string?> ResolveFromConfiguration(
        IConfiguration configuration,
        IEnumerable<string> keys)
    {
        foreach (var key in keys)
        {
            yield return configuration[key];
            var envKey = key.Replace(':', '_');
            if (!envKey.Equals(key, StringComparison.Ordinal))
            {
                yield return Environment.GetEnvironmentVariable(envKey);
            }

            yield return Environment.GetEnvironmentVariable(key);
        }
    }

    private static string? FirstNonEmpty(IEnumerable<string?> values) =>
        values.FirstOrDefault(v => !string.IsNullOrWhiteSpace(v));

    private static bool Truthy(string? raw) =>
        !string.IsNullOrWhiteSpace(raw)
        && (raw.Equals("1", StringComparison.OrdinalIgnoreCase)
            || raw.Equals("true", StringComparison.OrdinalIgnoreCase)
            || raw.Equals("yes", StringComparison.OrdinalIgnoreCase)
            || raw.Equals("on", StringComparison.OrdinalIgnoreCase));
}
