using Azure.Core;
using Azure.Identity;

namespace Common.Fabric.Security;

public static class AzureCredentialFactory
{
    public static TokenCredential Create()
    {
        var federatedTokenFile = Environment.GetEnvironmentVariable("AZURE_FEDERATED_TOKEN_FILE");
        if (!string.IsNullOrWhiteSpace(federatedTokenFile) && File.Exists(federatedTokenFile))
        {
            return new WorkloadIdentityCredential();
        }

        return new DefaultAzureCredential(new DefaultAzureCredentialOptions
        {
            ExcludeInteractiveBrowserCredential = true,
            ExcludeVisualStudioCredential = true,
            ExcludeAzurePowerShellCredential = false,
            ExcludeAzureCliCredential = false,
            ExcludeWorkloadIdentityCredential = true,
            ExcludeManagedIdentityCredential = false,
            ExcludeEnvironmentCredential = false
        });
    }
}
