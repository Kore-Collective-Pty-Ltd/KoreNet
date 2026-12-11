using Azure.Identity;
using Azure.Security.KeyVault.Secrets;
using Microsoft.Extensions.Configuration;

namespace KoreNet.Config.Providers;

/// <summary>
/// Azure Key Vault configuration provider for KoreNet secrets
/// </summary>
public class AzureKeyVaultConfigProvider : ConfigurationProvider
{
    private readonly string _vaultUri;
    private readonly string[] _secretNames;
    
    public AzureKeyVaultConfigProvider(string vaultUri, string[]? secretNames = null)
    {
        _vaultUri = vaultUri;
        _secretNames = secretNames ?? Array.Empty<string>();
    }
    
    public override void Load()
    {
        if (string.IsNullOrEmpty(_vaultUri))
            return;
            
        try
        {
            var credential = !string.IsNullOrWhiteSpace(Environment.GetEnvironmentVariable("AZURE_FEDERATED_TOKEN_FILE"))
                ? (Azure.Core.TokenCredential)new WorkloadIdentityCredential()
                : new DefaultAzureCredential();
            var client = new SecretClient(new Uri(_vaultUri), credential);
            
            if (_secretNames.Length > 0)
            {
                foreach (var secretName in _secretNames)
                {
                    try
                    {
                        var secret = client.GetSecret(secretName);
                        var key = NormalizeKey(secretName);
                        Data[key] = secret.Value.Value;
                    }
                    catch (Exception)
                    {
                        // Secret not found or access denied, skip
                    }
                }
            }
            else
            {
                // Load all secrets
                foreach (var secretProperties in client.GetPropertiesOfSecrets())
                {
                    try
                    {
                        var secret = client.GetSecret(secretProperties.Name);
                        var key = NormalizeKey(secretProperties.Name);
                        Data[key] = secret.Value.Value;
                    }
                    catch (Exception)
                    {
                        // Secret not found or access denied, skip
                    }
                }
            }
        }
        catch (Exception)
        {
            // Key Vault not accessible, continue without secrets
        }
    }
    
    private static string NormalizeKey(string key)
    {
        // Convert Key Vault naming convention to configuration key format
        // e.g., "KoreNet--Security--JwtSecret" -> "KoreNet:Security:JwtSecret"
        return key.Replace("--", ConfigurationPath.KeyDelimiter);
    }
}

/// <summary>
/// Configuration source for Azure Key Vault
/// </summary>
public class AzureKeyVaultConfigSource : IConfigurationSource
{
    public string VaultUri { get; set; } = string.Empty;
    public string[]? SecretNames { get; set; }
    
    public IConfigurationProvider Build(IConfigurationBuilder builder)
    {
        return new AzureKeyVaultConfigProvider(VaultUri, SecretNames);
    }
}

/// <summary>
/// Extension methods for adding Azure Key Vault configuration
/// </summary>
public static class AzureKeyVaultConfigExtensions
{
    public static IConfigurationBuilder AddAzureKeyVault(
        this IConfigurationBuilder builder, 
        string vaultUri, 
        string[]? secretNames = null)
    {
        builder.Add(new AzureKeyVaultConfigSource
        {
            VaultUri = vaultUri,
            SecretNames = secretNames
        });
        return builder;
    }
}
