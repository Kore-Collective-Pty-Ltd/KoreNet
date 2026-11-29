using System.Security.Cryptography.X509Certificates;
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
        "CapitecApi:TransportCertificatePfxBase64",
        "CapitecApi__TransportCertificatePfxBase64",
        "CAPITEC_TRANSPORT_CERT_PFX_BASE64",
        "CAPITEC-TRANSPORT-CERT-PFX",
        "bank-capitec-transport-cert-pfx",
    ];

    private static readonly string[] TransportCertificatePasswordKeys =
    [
        "CapitecApi:TransportCertificatePassword",
        "CapitecApi__TransportCertificatePassword",
        "CAPITEC_TRANSPORT_CERT_PASSWORD",
        "CAPITEC-TRANSPORT-CERT-PASSWORD",
        "bank-capitec-transport-cert-password",
    ];

    private static readonly string[] TrustedTopologyKeys =
    [
        "CapitecApi:TrustedTopology",
        "CapitecApi__TrustedTopology",
        "CAPITEC_TRUSTED_TOPOLOGY",
        "CAPITEC-TRUSTED-TOPOLOGY",
    ];

    private static readonly string[] TrustedTopologyReferenceKeys =
    [
        "CapitecApi:TrustedTopologyReference",
        "CapitecApi__TrustedTopologyReference",
        "CAPITEC_TRUSTED_TOPOLOGY_REFERENCE",
        "CAPITEC-TRUSTED-TOPOLOGY-REFERENCE",
    ];

    private static readonly string[] H2HAuthUrlKeys =
    [
        "CapitecApi:H2H:AuthUrl",
        "CapitecApi__H2H__AuthUrl",
        "CAPITEC_H2H_AUTH_URL",
        "CAPITEC-H2H-AUTH-URL",
        "bank-capitec-h2h-auth-url",
    ];

    private static readonly string[] AuthUrlKeys =
    [
        "CapitecApi:AuthUrl",
        "CapitecApi__AuthUrl",
        "CAPITEC_AUTH_URL",
        "CAPITEC-AUTH-URL",
    ];

    private static readonly string[] CfAccessClientIdKeys =
    [
        "CapitecApi:CfAccessClientId",
        "CapitecApi__CfAccessClientId",
        "CAPITEC_CF_ACCESS_CLIENT_ID",
        "CAPITEC-CF-ACCESS-CLIENT-ID",
    ];

    private static readonly string[] CfAccessClientSecretKeys =
    [
        "CapitecApi:CfAccessClientSecret",
        "CapitecApi__CfAccessClientSecret",
        "CAPITEC_CF_ACCESS_CLIENT_SECRET",
        "CAPITEC-CF-ACCESS-CLIENT-SECRET",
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

    public static bool IsTransportCertificateConfigured(IConfiguration configuration)
    {
        var pfx = FirstNonEmpty(configuration, TransportCertificateKeys);
        // A REPLACE_ME / PENDING_* sentinel is not a certificate: treat it as unprovisioned
        // so the transport guard stays fail-closed rather than crashing on invalid base64.
        return !string.IsNullOrWhiteSpace(pfx) && !IsPlaceholder(pfx);
    }

    /// <summary>
    /// Loads the bank-issued transport certificate used for mutual TLS to Capitec's gateway.
    /// Returns null when none is provisioned. KoreNet-internal certificates are NOT a substitute:
    /// Capitec's edge will reject any chain it did not issue, so a missing certificate must
    /// surface as a transport failure rather than a silent fallback to one-way TLS.
    /// </summary>
    public static X509Certificate2? ResolveTransportCertificate(IConfiguration configuration)
    {
        var pfxBase64 = FirstNonEmpty(configuration, TransportCertificateKeys);
        if (string.IsNullOrWhiteSpace(pfxBase64) || IsPlaceholder(pfxBase64))
        {
            return null;
        }

        byte[] pfxBytes;
        try
        {
            pfxBytes = Convert.FromBase64String(pfxBase64.Trim());
        }
        catch (FormatException ex)
        {
            throw new InvalidOperationException(
                "Capitec transport certificate is not valid base64 PKCS#12 material.", ex);
        }

        var password = FirstNonEmpty(configuration, TransportCertificatePasswordKeys);
        try
        {
            return X509CertificateLoader.LoadPkcs12(pfxBytes, password);
        }
        catch (Exception ex)
        {
            throw new InvalidOperationException(
                "Capitec transport certificate could not be loaded (bad password or corrupt PKCS#12).", ex);
        }
    }

    /// <summary>Cloudflare Access service-token client id, when the bank's edge fronts CF Zero Trust.</summary>
    public static string? ResolveCfAccessClientId(IConfiguration configuration) =>
        FirstNonEmpty(configuration, CfAccessClientIdKeys);

    /// <summary>Cloudflare Access service-token client secret.</summary>
    public static string? ResolveCfAccessClientSecret(IConfiguration configuration) =>
        FirstNonEmpty(configuration, CfAccessClientSecretKeys);

    /// <summary>
    /// Resolves the OAuth token endpoint for a rail. Fail-closed: Capitec must supply the
    /// endpoint in its H2H onboarding pack; KoreNet does not guess bank hostnames.
    /// </summary>
    public static string ResolveAuthUrl(IConfiguration configuration, CapitecRail rail = CapitecRail.H2H)
    {
        var keys = rail == CapitecRail.H2H ? H2HAuthUrlKeys : AuthUrlKeys;
        var value = FirstNonEmpty(configuration, keys);
        var canonicalAlias = rail == CapitecRail.H2H ? "CAPITEC-H2H-AUTH-URL" : "CAPITEC-AUTH-URL";
        if (string.IsNullOrWhiteSpace(value) || IsPlaceholder(value))
        {
            throw new InvalidOperationException(
                $"Capitec endpoint {canonicalAlias} is not configured. "
                + "Use the bank-supplied endpoint; KoreNet does not guess bank hostnames.");
        }

        if (!Uri.TryCreate(value, UriKind.Absolute, out var uri)
            || uri.Scheme != Uri.UriSchemeHttps)
        {
            throw new InvalidOperationException(
                $"Capitec H2H endpoint {canonicalAlias} must be an absolute HTTPS URL.");
        }

        return uri.ToString();
    }

    // --- Per-rail arm state ---
    // A rail transmits only when it is BOTH configured (credentials captured)
    // AND armed. Arm state persists as the Key Vault / config value
    // "<PREFIX>-ARMED" = "true"|"false". Sandbox defaults armed (non-production);
    // production and H2H default DISARMED (fail-closed) until explicitly armed.

    public static bool IsRailConfigured(IConfiguration configuration, CapitecRail rail)
    {
        var clientId = ResolveClientId(configuration, rail);
        var clientSecret = ResolveClientSecret(configuration, rail);
        var apiKey = ResolveApiKey(configuration, rail);
        return !string.IsNullOrWhiteSpace(clientId)
            && !string.IsNullOrWhiteSpace(clientSecret)
            && !string.IsNullOrWhiteSpace(apiKey)
            && !IsPlaceholder(clientId)
            && !IsPlaceholder(clientSecret)
            && !IsPlaceholder(apiKey);
    }

    public static bool ResolveRailArmed(IConfiguration configuration, CapitecRail rail)
    {
        var prefix = AliasPrefix(rail);
        var raw = FirstNonEmpty(configuration,
        [
            $"CapitecApi:{rail}:Armed",
            $"CapitecApi__{rail}__Armed",
            $"{prefix}-ARMED",
            $"{prefix.Replace('-', '_')}_ARMED",
        ]);

        if (raw is null)
        {
            // Fail-closed default: only sandbox is armed by default.
            return rail == CapitecRail.Sandbox;
        }

        return Truthy(raw);
    }

    /// <summary>A rail is transmit-ready only when it is armed AND its credentials are captured.</summary>
    public static bool IsRailTransmitReady(IConfiguration configuration, CapitecRail rail) =>
        ResolveRailArmed(configuration, rail) && IsRailConfigured(configuration, rail);

    /// <summary>
    /// Fail-closed guard used on the transmit path: throws unless the rail is
    /// both configured and armed.
    /// </summary>
    public static void EnsureRailTransmitReady(IConfiguration configuration, CapitecRail rail)
    {
        EnsureOAuthConfigured(configuration, rail);
        if (!ResolveRailArmed(configuration, rail))
        {
            var railName = rail.ToString().ToLowerInvariant();
            throw new InvalidOperationException(
                $"Capitec {railName} rail is DISARMED. Arm it via "
                + $"POST /api/v1/capitec/rails/{railName}/arm before it can transmit.");
        }
    }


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

    public static void EnsureTransportSecurityConfigured(
        IConfiguration configuration,
        CapitecRail rail = CapitecRail.Production)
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