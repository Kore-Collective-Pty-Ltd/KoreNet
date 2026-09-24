using Azure.Core;
using Azure.Identity;
using Microsoft.Extensions.Configuration;

namespace KoreNet.API.Services;

public static class MicrosoftGraphCredentialFactory
{
    public static TokenCredential Create(
        IConfiguration configuration,
        Func<string, string?>? getEnvironmentVariable = null)
    {
        getEnvironmentVariable ??= Environment.GetEnvironmentVariable;

        var tenantId = FirstConfigured(
            configuration["MicrosoftGraph:TenantId"],
            getEnvironmentVariable("AZURE_TENANT_ID"));
        var clientId = FirstConfigured(
            configuration["MicrosoftGraph:ClientId"],
            getEnvironmentVariable("AZURE_CLIENT_ID"));
        var tokenFilePath = getEnvironmentVariable("AZURE_FEDERATED_TOKEN_FILE");

        if (!string.IsNullOrWhiteSpace(tokenFilePath))
        {
            Require(tenantId, "Microsoft Graph tenant ID");
            Require(clientId, "Microsoft Graph client ID");

            return new WorkloadIdentityCredential(new WorkloadIdentityCredentialOptions
            {
                TenantId = tenantId,
                ClientId = clientId,
                TokenFilePath = tokenFilePath,
            });
        }

        var clientSecret = FirstConfigured(
            configuration["MicrosoftGraph:ClientSecret"],
            getEnvironmentVariable("AZURE_CLIENT_SECRET"));
        Require(tenantId, "Microsoft Graph tenant ID");
        Require(clientId, "Microsoft Graph client ID");
        Require(clientSecret, "Microsoft Graph client secret");

        return new ClientSecretCredential(tenantId, clientId, clientSecret);
    }

    public static void ValidateConfiguration(
        IConfiguration configuration,
        Func<string, string?>? getEnvironmentVariable = null)
        => _ = Create(configuration, getEnvironmentVariable);

    private static string? FirstConfigured(params string?[] values)
        => values.FirstOrDefault(value => !string.IsNullOrWhiteSpace(value) && !IsPlaceholder(value));

    private static bool IsPlaceholder(string value)
        => value.Contains("${", StringComparison.Ordinal)
            || value.Contains("#{", StringComparison.Ordinal)
            || value.Contains("REPLACE", StringComparison.OrdinalIgnoreCase)
            || value.Contains("CHANGEME", StringComparison.OrdinalIgnoreCase);

    private static void Require(string? value, string name)
    {
        if (string.IsNullOrWhiteSpace(value))
        {
            throw new InvalidOperationException(
                $"[PRODUCTION-ENFORCEMENT] {name} is required. Configure a Graph app registration " +
                "or AKS Workload Identity with AZURE_FEDERATED_TOKEN_FILE.");
        }
    }
}