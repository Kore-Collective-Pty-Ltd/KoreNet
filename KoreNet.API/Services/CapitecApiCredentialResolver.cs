using Microsoft.Extensions.Configuration;

namespace KoreNet.API.Services;

public enum CapitecRail
{
    Production = 0,
    Sandbox = 1,
    H2H = 2,
}

/// <summary>
/// Resolves Capitec H2H / Open Banking OAuth settings from Key Vault aliases, mirroring
/// <see cref="StandardBankApiCredentialResolver"/>. Rail-aware: each rail carries its own
/// captured credential set so an H2H submission can never authenticate with another rail's
/// credentials. Every guard here fails closed.
/// </summary>
public static class CapitecApiCredentialResolver
{
    private static readonly string[] ClientIdKeys =
    [
        "CapitecApi:ClientId",
        "CapitecApi__ClientId",
        "CAPITEC_CLIENT_ID",
        "CAPITEC-CLIENT-ID",
        "bank-capitec-client-id",
    ];

    private static readonly string[] ClientSecretKeys =
    [
        "CapitecApi:ClientSecret",
        "CapitecApi__ClientSecret",
        "CAPITEC_CLIENT_SECRET",
        "CAPITEC-CLIENT-SECRET",
        "bank-capitec-client-secret",
    ];

    private static readonly string[] ApiKeyKeys =
    [
        "CapitecApi:ApiKey",
        "CapitecApi__ApiKey",
        "CAPITEC_API_KEY",
        "CAPITEC-API-KEY",
    ];

    private static readonly string[] ChannelIdKeys =
    [
        "CapitecApi:ChannelId",
        "CapitecApi__ChannelId",
        "CAPITEC_CHANNEL_ID",
        "capitec-channel-id",
    ];

    private static readonly string[] H2HClientIdKeys =
    [
        "CapitecApi:H2H:ClientId",
        "CapitecApi__H2H__ClientId",
        "CAPITEC_H2H_CLIENT_ID",
        "CAPITEC-H2H-CLIENT-ID",
        "bank-capitec-h2h-client-id",
    ];

    private static readonly string[] H2HClientSecretKeys =
    [
        "CapitecApi:H2H:ClientSecret",
        "CapitecApi__H2H__ClientSecret",
        "CAPITEC_H2H_CLIENT_SECRET",
        "CAPITEC-H2H-CLIENT-SECRET",
        "bank-capitec-h2h-client-secret",
    ];

    private static readonly string[] H2HApiKeyKeys =
    [
        "CapitecApi:H2H:ApiKey",
        "CapitecApi__H2H__ApiKey",
        "CAPITEC_H2H_API_KEY",
        "CAPITEC-H2H-API-KEY",
    ];

    private static readonly string[] BaseUrlKeys =
    [
        "CapitecApi:BaseUrl",
        "CapitecApi__BaseUrl",
        "CAPITEC_API_BASE",
        "CAPITEC-API-BASE-URL",
    ];

    private static readonly string[] H2HBaseUrlKeys =
    [
        "CapitecApi:H2H:BaseUrl",
        "CapitecApi__H2H__BaseUrl",
        "CAPITEC_H2H_API_BASE",
        "CAPITEC-H2H-API-BASE-URL",
    ];

    // --- Sandbox rail credential sets (independent from production/H2H) ---

    private static readonly string[] SandboxClientIdKeys =
    [
        "CapitecApi:Sandbox:ClientId",
        "CapitecApi__Sandbox__ClientId",
        "CAPITEC_SANDBOX_CLIENT_ID",
        "CAPITEC-SANDBOX-CLIENT-ID",
        "bank-capitec-sandbox-client-id",
    ];

    private static readonly string[] SandboxClientSecretKeys =
    [
        "CapitecApi:Sandbox:ClientSecret",
        "CapitecApi__Sandbox__ClientSecret",
        "CAPITEC_SANDBOX_CLIENT_SECRET",
        "CAPITEC-SANDBOX-CLIENT-SECRET",
        "bank-capitec-sandbox-client-secret",
    ];

    private static readonly string[] SandboxApiKeyKeys =
    [
        "CapitecApi:Sandbox:ApiKey",
        "CapitecApi__Sandbox__ApiKey",
        "CAPITEC_SANDBOX_API_KEY",
        "CAPITEC-SANDBOX-API-KEY",
    ];

    private static readonly string[] SandboxBaseUrlKeys =
    [
        "CapitecApi:Sandbox:BaseUrl",
        "CapitecApi__Sandbox__BaseUrl",
        "CAPITEC_SANDBOX_API_BASE",
        "CAPITEC-SANDBOX-API-BASE-URL",
    ];

    private static readonly string[] TransportCertificateKeys =
    [
        "CapitecApi:TransportCertificatePfx",
        "CapitecApi__TransportCertificatePfx",
        "CAPITEC-TRANSPORT-CERT-PFX",
    ];

    private static readonly string[] TrustedTopologyKeys =
    [
        "CapitecApi:TrustedTopology",
        "CapitecApi__TrustedTopology",
        "CAPITEC_TRUSTED_TOPOLOGY",
    ];

    private static readonly string[] TrustedTopologyReferenceKeys =
    [
        "CapitecApi:TrustedTopologyReference",
        "CapitecApi__TrustedTopologyReference",
        "CAPITEC_TRUSTED_TOPOLOGY_REFERENCE",
    ];

    private static readonly string[] ApNumberKeys =
    [
        "KoreNet:ApNumber",
        "KORENET_AP_NUMBER",
        "KORENET_ASN",
    ];

    public static string AliasPrefix(CapitecRail rail) => rail switch
    {
        CapitecRail.Sandbox => "CAPITEC-SANDBOX",
        CapitecRail.H2H => "CAPITEC-H2H",
        _ => "CAPITEC",
    };

    public static string? ResolveClientId(IConfiguration configuration, CapitecRail rail = CapitecRail.Production) =>
        rail switch
        {
            CapitecRail.H2H => FirstNonEmpty(configuration, H2HClientIdKeys),
            CapitecRail.Sandbox => FirstNonEmpty(configuration, SandboxClientIdKeys),
            _ => FirstNonEmpty(configuration, ClientIdKeys),
        };

    public static string? ResolveClientSecret(IConfiguration configuration, CapitecRail rail = CapitecRail.Production) =>
        rail switch
        {
            CapitecRail.H2H => FirstNonEmpty(configuration, H2HClientSecretKeys),
            CapitecRail.Sandbox => FirstNonEmpty(configuration, SandboxClientSecretKeys),
            _ => FirstNonEmpty(configuration, ClientSecretKeys),
        };

    public static string? ResolveApiKey(IConfiguration configuration, CapitecRail rail = CapitecRail.Production) =>
        rail switch
        {
            CapitecRail.H2H => FirstNonEmpty(configuration, H2HApiKeyKeys),
            CapitecRail.Sandbox => FirstNonEmpty(configuration, SandboxApiKeyKeys),
            _ => FirstNonEmpty(configuration, ApiKeyKeys),
        };

    public static string? ResolveChannelId(IConfiguration configuration) =>
        FirstNonEmpty(configuration, ChannelIdKeys);

    public static string? ResolveApNumber(IConfiguration configuration) =>
        FirstNonEmpty(configuration, ApNumberKeys);

    public static string? ResolveTrustedTopologyReference(IConfiguration configuration) =>
        FirstNonEmpty(configuration, TrustedTopologyReferenceKeys);

    /// <summary>
    /// Capitec's H2H endpoint is not published in this repository. Returning null rather than a
    /// plausible-looking default is deliberate: a guessed host would make the rail appear wired
    /// while every submission failed, or worse, sent a payment instruction somewhere unintended.
    /// </summary>
    public static string? ResolveBaseUrl(IConfiguration configuration, CapitecRail rail = CapitecRail.Production) =>
        rail switch
        {
            CapitecRail.H2H => FirstNonEmpty(configuration, H2HBaseUrlKeys),
            CapitecRail.Sandbox => FirstNonEmpty(configuration, SandboxBaseUrlKeys),
            _ => FirstNonEmpty(configuration, BaseUrlKeys),
        };

    public static bool IsTransportCertificateConfigured(IConfiguration configuration) =>
        !string.IsNullOrWhiteSpace(FirstNonEmpty(configuration, TransportCertificateKeys));

    public static bool IsTrustedTopologyConfigured(IConfiguration configuration) =>
        Truthy(FirstNonEmpty(configuration, TrustedTopologyKeys))
        && !string.IsNullOrWhiteSpace(ResolveApNumber(configuration));

    public static void EnsureOAuthConfigured(IConfiguration configuration, CapitecRail rail = CapitecRail.Production)
    {
        var clientId = ResolveClientId(configuration, rail);
        var clientSecret = ResolveClientSecret(configuration, rail);
        var apiKey = ResolveApiKey(configuration, rail);
        var prefix = AliasPrefix(rail);

        if (string.IsNullOrWhiteSpace(clientId)
            || string.IsNullOrWhiteSpace(clientSecret)
            || string.IsNullOrWhiteSpace(apiKey))
        {
            throw new InvalidOperationException(
                $"Capitec {rail.ToString().ToLowerInvariant()} rail credentials are not captured. "
                + $"Mount {prefix}-CLIENT-ID / {prefix}-CLIENT-SECRET / {prefix}-API-KEY in "
                + "koreconfigsa. Capitec must issue these; they cannot be generated locally.");
        }

        if (IsPlaceholder(clientId) || IsPlaceholder(clientSecret) || IsPlaceholder(apiKey))
        {
            throw new InvalidOperationException(
                $"Capitec {rail.ToString().ToLowerInvariant()} rail credentials resolve to "
                + $"placeholder values (REPLACE_ME / PENDING_*). Replace {prefix}-CLIENT-ID, "
                + $"{prefix}-CLIENT-SECRET and {prefix}-API-KEY in koreconfigsa with the "
                + "values Capitec issued via its H2H onboarding pack.");
        }

        if (string.Equals(clientId, clientSecret, StringComparison.Ordinal))
        {
            throw new InvalidOperationException(
                $"Capitec {rail.ToString().ToLowerInvariant()} rail client id and client secret are "
                + "identical, so they are a placeholder rather than an issued credential pair. "
                + $"Replace {prefix}-CLIENT-ID and {prefix}-CLIENT-SECRET with the values Capitec issued.");
        }
    }

    public static void EnsureTransportSecurityConfigured(IConfiguration configuration)
    {
        if (IsTransportCertificateConfigured(configuration) || IsTrustedTopologyConfigured(configuration))
        {
            return;
        }

        throw new InvalidOperationException(
            "Capitec transport authentication is not provisioned. Either supply the bank-issued "
            + "transport certificate as base64 PKCS#12 in Key Vault alias CAPITEC-TRANSPORT-CERT-PFX, "
            + "or, where Capitec has admitted the KoreNet topology, set CapitecApi:TrustedTopology=true "
            + "with the allowlisted KORENET_AP_NUMBER and Capitec's CapitecApi:TrustedTopologyReference. "
            + "KoreNet-internal certificates are not accepted by Capitec's gateway.");
    }

    public static string EnsureBaseUrlConfigured(IConfiguration configuration, CapitecRail rail = CapitecRail.H2H)
    {
        var baseUrl = ResolveBaseUrl(configuration, rail);
        if (string.IsNullOrWhiteSpace(baseUrl) || IsPlaceholder(baseUrl))
        {
            throw new InvalidOperationException(
                $"Capitec {AliasPrefix(rail)}-API-BASE-URL is not configured. Supply the endpoint from "
                + "Capitec's H2H onboarding pack. A default is deliberately not assumed: a guessed host "
                + "would either fail every submission or send a payment instruction somewhere unintended.");
        }

        if (!Uri.TryCreate(baseUrl, UriKind.Absolute, out var uri)
            || uri.Scheme != Uri.UriSchemeHttps)
        {
            throw new InvalidOperationException(
                $"Capitec {AliasPrefix(rail)}-API-BASE-URL must be an absolute https URL.");
        }

        return baseUrl;
    }

    private static string? FirstNonEmpty(IConfiguration configuration, IEnumerable<string> keys)
    {
        foreach (var key in keys)
        {
            var value = configuration[key];
            if (!string.IsNullOrWhiteSpace(value))
            {
                return value.Trim();
            }

            var env = Environment.GetEnvironmentVariable(key);
            if (!string.IsNullOrWhiteSpace(env))
            {
                return env.Trim();
            }
        }

        return null;
    }

    /// <summary>
    /// Key Vault placeholder sentinels pre-created so CSI mounts exist before the
    /// bank issues real values. Any of these (or a "PENDING_*" marker such as
    /// PENDING_BANK_SUPPLIED_ENDPOINT) must be treated as unset.
    /// </summary>
    private static bool IsPlaceholder(string? value)
    {
        if (string.IsNullOrWhiteSpace(value))
        {
            return true;
        }

        var trimmed = value.Trim();
        return trimmed.Equals("REPLACE_ME", StringComparison.OrdinalIgnoreCase)
            || trimmed.Equals("PENDING", StringComparison.OrdinalIgnoreCase)
            || trimmed.Equals("CHANGEME", StringComparison.OrdinalIgnoreCase)
            || trimmed.Equals("TBD", StringComparison.OrdinalIgnoreCase)
            || trimmed.StartsWith("PENDING_", StringComparison.OrdinalIgnoreCase);
    }

    private static bool Truthy(string? value) =>
        !string.IsNullOrWhiteSpace(value)
        && (value.Equals("true", StringComparison.OrdinalIgnoreCase)
            || value.Equals("1", StringComparison.Ordinal)
            || value.Equals("yes", StringComparison.OrdinalIgnoreCase));
}