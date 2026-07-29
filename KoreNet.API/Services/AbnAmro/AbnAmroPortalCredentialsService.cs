using Azure.Core;
using Azure.Identity;
using Azure.Security.KeyVault.Secrets;
using global::Common.Fabric.Audit;

namespace KoreNet.API.Services.AbnAmro;

public sealed class AbnAmroPortalCredentialsService : IAbnAmroPortalCredentialsService
{
    public const string ConfirmationPhraseRequired = "CONFIRM ABN AMRO PORTAL CREDENTIALS";

    private readonly IConfiguration _configuration;
    private readonly ILogger<AbnAmroPortalCredentialsService> _logger;
    private readonly IAuditTrail _auditTrail;

    public AbnAmroPortalCredentialsService(
        IConfiguration configuration,
        ILogger<AbnAmroPortalCredentialsService> logger,
        IAuditTrail auditTrail)
    {
        _configuration = configuration;
        _logger = logger;
        _auditTrail = auditTrail;
    }

    public Task<AbnAmroPortalCredentialStatus> GetStatusAsync(CancellationToken cancellationToken = default)
    {
        var status = new AbnAmroPortalCredentialStatus
        {
            ClientIdConfigured = Has(AbnAmroApiCredentialResolver.ResolveClientId(_configuration, AbnAmroRail.Production)),
            ClientSecretConfigured = Has(AbnAmroApiCredentialResolver.ResolveClientSecret(_configuration, AbnAmroRail.Production)),
            ApiKeyConfigured = Has(AbnAmroApiCredentialResolver.ResolveApiKey(_configuration, AbnAmroRail.Production)),
            BaseUrlConfigured = Has(AbnAmroApiCredentialResolver.ResolveBaseUrl(_configuration, AbnAmroRail.Production)),
            SandboxClientIdConfigured = Has(AbnAmroApiCredentialResolver.ResolveClientId(_configuration, AbnAmroRail.Sandbox)),
            SandboxClientSecretConfigured = Has(AbnAmroApiCredentialResolver.ResolveClientSecret(_configuration, AbnAmroRail.Sandbox)),
            SandboxApiKeyConfigured = Has(AbnAmroApiCredentialResolver.ResolveApiKey(_configuration, AbnAmroRail.Sandbox)),
            SandboxBaseUrlConfigured = Has(AbnAmroApiCredentialResolver.ResolveBaseUrl(_configuration, AbnAmroRail.Sandbox)),
            KeyVaultName = ResolveKeyVaultName(),
        };

        return Task.FromResult(status);
    }

    public async Task<AbnAmroPortalCredentialStoreResult> StoreAsync(
        AbnAmroPortalCredentialsStoreRequest request,
        string? operatorEmail,
        CancellationToken cancellationToken = default)
    {
        var correlationId = string.IsNullOrWhiteSpace(request.CorrelationId)
            ? Guid.NewGuid().ToString()
            : request.CorrelationId.Trim();

        var rail = AbnAmroApiCredentialResolver.ParseRail(request.Rail);
        var vaultName = ResolveKeyVaultName();

        if (!string.Equals(request.ConfirmationPhrase?.Trim(), ConfirmationPhraseRequired, StringComparison.Ordinal))
        {
            return Failure(correlationId, rail, vaultName,
                $"Confirmation phrase must be exactly: {ConfirmationPhraseRequired}");
        }

        if (!Has(request.ClientId) || !Has(request.ClientSecret) || !Has(request.ApiKey))
        {
            return Failure(correlationId, rail, vaultName,
                "clientId, clientSecret and apiKey are all required.");
        }

        var baseUrl = Has(request.BaseUrl)
            ? request.BaseUrl!.Trim().TrimEnd('/')
            : AbnAmroApiCredentialResolver.ResolveBaseUrl(_configuration, rail);

        if (!Uri.TryCreate(baseUrl, UriKind.Absolute, out var parsed)
            || (parsed.Scheme != Uri.UriSchemeHttps && parsed.Scheme != Uri.UriSchemeHttp))
        {
            return Failure(correlationId, rail, vaultName, "baseUrl must be an absolute http(s) URL.");
        }

        var vaultUrl = _configuration["Azure:KeyVault:Url"] ?? $"https://{vaultName}.vault.azure.net";
        var prefix = AbnAmroApiCredentialResolver.SecretPrefix(rail);
        var stored = new List<string>();

        try
        {
            var client = new SecretClient(new Uri(vaultUrl), CreateCredential());

            await client.SetSecretAsync($"{prefix}-CLIENT-ID", request.ClientId.Trim(), cancellationToken);
            stored.Add($"{prefix}-CLIENT-ID");
            await client.SetSecretAsync($"{prefix}-CLIENT-SECRET", request.ClientSecret.Trim(), cancellationToken);
            stored.Add($"{prefix}-CLIENT-SECRET");
            await client.SetSecretAsync($"{prefix}-API-KEY", request.ApiKey!.Trim(), cancellationToken);
            stored.Add($"{prefix}-API-KEY");
            await client.SetSecretAsync($"{prefix}-API-BASE-URL", baseUrl, cancellationToken);
            stored.Add($"{prefix}-API-BASE-URL");
        }
        catch (Exception ex)
        {
            _logger.LogError(
                ex,
                "ABN AMRO portal credential store failed. CorrelationId={CorrelationId} Rail={Rail} Vault={Vault}",
                correlationId,
                rail,
                vaultName);

            return Failure(correlationId, rail, vaultName,
                "Failed to store credentials in Key Vault. Check the API workload identity has "
                + "Key Vault Secrets Officer on " + vaultName + ".");
        }

        await _auditTrail.LogAsync("ABN_AMRO_PORTAL_CREDENTIALS_STORED", new
        {
            correlationId,
            rail = AbnAmroApiCredentialResolver.RailName(rail),
            keyVaultName = vaultName,
            storedSecretNames = stored,
            operatorEmail = operatorEmail ?? "portal-upload",
            timestamp = DateTime.UtcNow,
        });

        var status = await GetStatusAsync(cancellationToken);
        return new AbnAmroPortalCredentialStoreResult
        {
            Success = true,
            CorrelationId = correlationId,
            Rail = AbnAmroApiCredentialResolver.RailName(rail),
            KeyVaultName = vaultName,
            StoredSecretNames = [.. stored],
            Message = $"ABN AMRO {AbnAmroApiCredentialResolver.RailName(rail)} credentials stored in Key Vault.",
            Status = status,
        };
    }

    /// <summary>
    /// Prefers the injected AKS workload identity; falls back to the ambient chain so the
    /// service still works outside the cluster.
    /// </summary>
    private TokenCredential CreateCredential()
    {
        var tenantId = Environment.GetEnvironmentVariable("AZURE_TENANT_ID");
        var tokenFilePath = Environment.GetEnvironmentVariable("AZURE_FEDERATED_TOKEN_FILE");
        var clientId = _configuration["AbnAmroCredentials:ManagedIdentityClientId"]
            ?? Environment.GetEnvironmentVariable("AZURE_CLIENT_ID");

        if (Has(tenantId) && Has(tokenFilePath) && Has(clientId))
        {
            return new WorkloadIdentityCredential(new WorkloadIdentityCredentialOptions
            {
                TenantId = tenantId,
                ClientId = clientId,
                TokenFilePath = tokenFilePath,
            });
        }

        return new DefaultAzureCredential();
    }

    private string ResolveKeyVaultName() =>
        _configuration["Azure:KeyVault:Name"]
        ?? Environment.GetEnvironmentVariable("KEYVAULT_NAME")
        ?? "koreconfigsa";

    private AbnAmroPortalCredentialStoreResult Failure(
        string correlationId,
        AbnAmroRail rail,
        string vaultName,
        string message) => new()
        {
            Success = false,
            CorrelationId = correlationId,
            Rail = AbnAmroApiCredentialResolver.RailName(rail),
            KeyVaultName = vaultName,
            Message = message,
        };

    private static bool Has(string? value) => !string.IsNullOrWhiteSpace(value);
}
