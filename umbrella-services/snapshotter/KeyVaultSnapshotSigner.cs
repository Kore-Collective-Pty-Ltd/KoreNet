using System.Text.Json.Nodes;
using Azure.Core;
using Azure.Identity;
using Azure.Security.KeyVault.Keys;
using Azure.Security.KeyVault.Keys.Cryptography;

namespace UmbrellaSnapshotter;

public sealed class KeyVaultSnapshotSigner
{
    private readonly IConfiguration _configuration;
    private readonly TokenCredential _credential;
    private KeyVaultKey? _key;
    private CryptographyClient? _cryptographyClient;

    public KeyVaultSnapshotSigner(IConfiguration configuration, TokenCredential credential)
    {
        _configuration = configuration;
        _credential = credential;
    }

    public async Task<JsonObject> SignAsync(string canonicalPayload, string payloadSha256, CancellationToken cancellationToken)
    {
        var digest = CanonicalJson.Sha256Bytes(canonicalPayload);
        var (key, client) = await EnsureInitializedAsync(cancellationToken);
        var signResult = await client.SignAsync(SignatureAlgorithm.RS256, digest, cancellationToken);
        if (signResult.Signature.Length == 0) throw new InvalidOperationException("Key Vault returned an empty RS256 signature");

        var verify = await client.VerifyAsync(SignatureAlgorithm.RS256, digest, signResult.Signature, cancellationToken);
        if (!verify.IsValid) throw new InvalidOperationException("Key Vault RS256 signature verification failed immediately after signing");

        return new JsonObject
        {
            ["algorithm"] = "RS256",
            ["signedAtUtc"] = DateTimeOffset.UtcNow.ToString("O"),
            ["signature"] = Convert.ToBase64String(signResult.Signature),
            ["keyId"] = key.Id.ToString(),
            ["keyName"] = key.Name,
            ["keyType"] = key.KeyType.ToString(),
            ["payloadSha256"] = payloadSha256,
            ["verification"] = "KEYVAULT_ROUNDTRIP_VERIFIED"
        };
    }

    private async Task<(KeyVaultKey Key, CryptographyClient Client)> EnsureInitializedAsync(CancellationToken cancellationToken)
    {
        if (_key is not null && _cryptographyClient is not null) return (_key, _cryptographyClient);

        var configuredKey = ConfigurationHelper.FirstNonEmpty(_configuration,
            "SNAPSHOT_SIGNING_KEY_NAME",
            "HSM_SIGNING_KEY_NAME",
            "LICK_SIGNING_KEY_ID") ?? "umbrella-snapshot-signing";
        var vaultUriText = ConfigurationHelper.FirstNonEmpty(_configuration,
            "SNAPSHOT_SIGNING_KEYVAULT_URI",
            "AZURE_KEYVAULT_URI",
            "AZURE_MANAGED_HSM_URI");

        Uri keyId;
        if (Uri.TryCreate(configuredKey, UriKind.Absolute, out var configuredKeyId) &&
            configuredKeyId.Scheme == Uri.UriSchemeHttps && configuredKeyId.AbsolutePath.Contains("/keys/", StringComparison.OrdinalIgnoreCase))
        {
            keyId = configuredKeyId;
        }
        else
        {
            if (!Uri.TryCreate(vaultUriText, UriKind.Absolute, out var vaultUri) || vaultUri.Scheme != Uri.UriSchemeHttps)
                throw new InvalidOperationException("SNAPSHOT_SIGNING_KEYVAULT_URI/AZURE_KEYVAULT_URI is not configured as an HTTPS Key Vault URI");
            keyId = new Uri(vaultUri, $"/keys/{configuredKey.Trim('/')}");
        }

        var vaultBase = new Uri(keyId.GetLeftPart(UriPartial.Authority));
        var keyName = keyId.Segments.Skip(2).FirstOrDefault()?.Trim('/');
        if (string.IsNullOrWhiteSpace(keyName)) throw new InvalidOperationException("Signing key name could not be resolved");

        var keyClient = new KeyClient(vaultBase, _credential);
        var response = await keyClient.GetKeyAsync(keyName, cancellationToken: cancellationToken);
        var key = response.Value;
        if (key.Properties.Enabled != true) throw new InvalidOperationException($"Signing key {keyName} is disabled");
        if (key.KeyType != KeyType.Rsa && key.KeyType != KeyType.RsaHsm)
            throw new InvalidOperationException($"Signing key {keyName} has unsupported type {key.KeyType}; RS256 requires RSA");

        _key = key;
        _cryptographyClient = new CryptographyClient(key.Id, _credential);
        return (_key, _cryptographyClient);
    }
}

public static class AzureCredentialFactory
{
    public static TokenCredential Create()
    {
        var federatedTokenFile = Environment.GetEnvironmentVariable("AZURE_FEDERATED_TOKEN_FILE");
        if (!string.IsNullOrWhiteSpace(federatedTokenFile) && File.Exists(federatedTokenFile))
        {
            // In AKS the workload-identity token is authoritative. Do not let unrelated
            // service-principal variables imported through envFrom shadow or mix with it.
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
