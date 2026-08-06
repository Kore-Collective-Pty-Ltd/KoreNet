using Microsoft.Extensions.Configuration;

namespace Sentinel.Core.Configuration;

/// <summary>
/// Resolves Microsoft Entra / M365 / Graph credentials from configuration and environment.
/// Canonical Key Vault names: MicrosoftGraph-TenantId, MicrosoftGraph-ClientId, MicrosoftGraph-ClientSecret.
/// In-context copy for the SentinelWebApi (Sentinel/API) image, which builds with the Sentinel/
/// directory as its Docker context and therefore cannot reference the repo-root Common.Fabric project.
/// Behaviour is identical to Common.Fabric.Configuration.EntraSecretResolver.
/// </summary>
public static class EntraSecretResolver
{
    public static string? ResolveTenantId(IConfiguration configuration) =>
        FirstNonEmpty(
            configuration["AzureAd:TenantId"],
            configuration["MicrosoftGraph:TenantId"],
            configuration["OpsNotifications:Email:TenantId"],
            Environment.GetEnvironmentVariable("AZURE_AD_TENANT_ID"),
            Environment.GetEnvironmentVariable("M365_TENANT_ID"),
            Environment.GetEnvironmentVariable("GRAPH_TENANT_ID"),
            Environment.GetEnvironmentVariable("AZURE_TENANT_ID"));

    public static string? ResolveClientId(IConfiguration configuration) =>
        FirstNonEmpty(
            configuration["AzureAd:ClientId"],
            configuration["MicrosoftGraph:ClientId"],
            configuration["OpsNotifications:Email:ClientId"],
            Environment.GetEnvironmentVariable("AZURE_AD_CLIENT_ID"),
            Environment.GetEnvironmentVariable("M365_CLIENT_ID"),
            Environment.GetEnvironmentVariable("GRAPH_CLIENT_ID"),
            InjectedIdentityEnv("AZURE_CLIENT_ID"));

    public static string? ResolveClientSecret(IConfiguration configuration) =>
        FirstNonEmpty(
            configuration["AzureAd:ClientSecret"],
            configuration["MicrosoftGraph:ClientSecret"],
            configuration["OpsNotifications:Email:ClientSecret"],
            Environment.GetEnvironmentVariable("AZURE_AD_CLIENT_SECRET"),
            Environment.GetEnvironmentVariable("M365_CLIENT_SECRET"),
            Environment.GetEnvironmentVariable("GRAPH_CLIENT_SECRET"),
            InjectedIdentityEnv("AZURE_CLIENT_SECRET"));

    public static string? ResolveCrmApiKey(IConfiguration configuration) =>
        FirstNonEmpty(
            configuration["Escalation:Crm:CrmApiKey"],
            configuration["CRM:ApiKey"],
            configuration["CRM_API_KEY"],
            Environment.GetEnvironmentVariable("CRM_API_KEY"),
            Environment.GetEnvironmentVariable("SENTINEL_BEARER"),
            Environment.GetEnvironmentVariable("SENTINEL-BEARER"));

    // Under AKS Workload Identity AZURE_CLIENT_ID/SECRET are a managed identity, which Entra
    // rejects on the Graph client-secret flow (AADSTS7000232). Explicit AZURE_AD_*, M365_* and
    // GRAPH_* values stay usable because those name a real App Registration.
    private static string? InjectedIdentityEnv(string name) =>
        string.IsNullOrEmpty(Environment.GetEnvironmentVariable("AZURE_FEDERATED_TOKEN_FILE"))
            ? Environment.GetEnvironmentVariable(name)
            : null;

    private static string? FirstNonEmpty(params string?[] values)
    {
        foreach (var value in values)
        {
            if (string.IsNullOrWhiteSpace(value))
                continue;

            var trimmed = value.Trim();
            if (trimmed.StartsWith("${", StringComparison.Ordinal) ||
                trimmed.StartsWith("#{", StringComparison.Ordinal) ||
                trimmed.Equals("placeholder", StringComparison.OrdinalIgnoreCase))
                continue;

            return trimmed;
        }

        return null;
    }
}
