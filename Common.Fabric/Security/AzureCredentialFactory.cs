using System;
using Azure.Core;
using Azure.Identity;

namespace Common.Fabric.Security
{
    /// <summary>
    /// Centralised construction of the token credential used for Azure SDK clients
    /// (Key Vault, Service Bus, Event Hubs, Storage). In AKS workload-identity pods the
    /// federated token file is projected, but legacy <c>AZURE_CLIENT_SECRET</c> material
    /// may still be present in the environment. <see cref="DefaultAzureCredential"/> prefers
    /// <c>EnvironmentCredential</c> over <c>WorkloadIdentityCredential</c>, so a stale secret
    /// shadows the federated identity and every Azure SDK call fails with AADSTS7000232.
    /// This factory prefers the federated workload identity whenever its token file is
    /// projected and otherwise falls back to the full default chain (local dev, CI).
    /// </summary>
    public static class AzureCredentialFactory
    {
        public static TokenCredential Create()
        {
            if (!string.IsNullOrWhiteSpace(Environment.GetEnvironmentVariable("AZURE_FEDERATED_TOKEN_FILE")))
            {
                return new WorkloadIdentityCredential();
            }

            return new DefaultAzureCredential();
        }
    }
}
