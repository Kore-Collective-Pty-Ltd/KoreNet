using Azure;
using Azure.Security.KeyVault.Secrets;
using global::Common.Fabric.Audit;
using KoreNet.API.Services;

namespace KoreNet.API.Services.StandardBank;

public sealed class StandardBankPortalCredentialsService : IStandardBankPortalCredentialsService
{
    public const string ConfirmationPhraseRequired = "CONFIRM STANDARD BANK PORTAL CREDENTIALS";

    private readonly IConfiguration _configuration;
    private readonly ILogger<StandardBankPortalCredentialsService> _logger;
    private readonly IAuditTrail _auditTrail;

    public StandardBankPortalCredentialsService(
        IConfiguration configuration,
        ILogger<StandardBankPortalCredentialsService> logger,
        IAuditTrail auditTrail)
    {
        _configuration = configuration;
        _logger = logger;
        _auditTrail = auditTrail;
    }

    public Task<StandardBankPortalCredentialStatus> GetStatusAsync(CancellationToken cancellationToken = default)
    {
        var status = new StandardBankPortalCredentialStatus
        {
            ClientIdConfigured = !string.IsNullOrWhiteSpace(StandardBankApiCredentialResolver.ResolveClientId(_configuration, StandardBankRail.Production)),
            ClientSecretConfigured = !string.IsNullOrWhiteSpace(StandardBankApiCredentialResolver.ResolveClientSecret(_configuration, StandardBankRail.Production)),
            ApiKeyConfigured = !string.IsNullOrWhiteSpace(StandardBankApiCredentialResolver.ResolveApiKey(_configuration, StandardBankRail.Production)),
            BaseUrlConfigured = !string.IsNullOrWhiteSpace(StandardBankApiCredentialResolver.ResolveBaseUrl(_configuration, StandardBankRail.Production)),
            SandboxClientIdConfigured = !string.IsNullOrWhiteSpace(StandardBankApiCredentialResolver.ResolveClientId(_configuration, StandardBankRail.Sandbox)),
            SandboxClientSecretConfigured = !string.IsNullOrWhiteSpace(StandardBankApiCredentialResolver.ResolveClientSecret(_configuration, StandardBankRail.Sandbox)),
            SandboxApiKeyConfigured = !string.IsNullOrWhiteSpace(StandardBankApiCredentialResolver.ResolveApiKey(_configuration, StandardBankRail.Sandbox)),
            SandboxBaseUrlConfigured = !string.IsNullOrWhiteSpace(StandardBankApiCredentialResolver.ResolveBaseUrl(_configuration, StandardBankRail.Sandbox)),
            H2HClientIdConfigured = !string.IsNullOrWhiteSpace(StandardBankApiCredentialResolver.ResolveClientId(_configuration, StandardBankRail.H2H)),
            H2HClientSecretConfigured = !string.IsNullOrWhiteSpace(StandardBankApiCredentialResolver.ResolveClientSecret(_configuration, StandardBankRail.H2H)),
            H2HApiKeyConfigured = !string.IsNullOrWhiteSpace(StandardBankApiCredentialResolver.ResolveApiKey(_configuration, StandardBankRail.H2H)),
            H2HBaseUrlConfigured = !string.IsNullOrWhiteSpace(StandardBankApiCredentialResolver.ResolveBaseUrl(_configuration, StandardBankRail.H2H)),
            KeyVaultName = ResolveKeyVaultName(),
        };
        return Task.FromResult(status);
    }

    public async Task<StandardBankPortalCredentialStoreResult> StoreAsync(
        StandardBankPortalCredentialsStoreRequest request,
        string? operatorEmail,
        CancellationToken cancellationToken = default)
    {
        var correlationId = string.IsNullOrWhiteSpace(request.CorrelationId)
            ? $"SB-CRED-{Guid.NewGuid():N}"[..24]
            : request.CorrelationId.Trim();

        if (!string.Equals(
                request.ConfirmationPhrase?.Trim(),
                ConfirmationPhraseRequired,
                StringComparison.Ordinal))
        {
            return new StandardBankPortalCredentialStoreResult
            {
                Success = false,
                CorrelationId = correlationId,
                Message = $"Confirmation phrase must be exactly: {ConfirmationPhraseRequired}",
            };
        }

        if (string.IsNullOrWhiteSpace(request.ClientId)
            || string.IsNullOrWhiteSpace(request.ClientSecret)
            || string.IsNullOrWhiteSpace(request.ApiKey))
        {
            return new StandardBankPortalCredentialStoreResult
            {
                Success = false,
                CorrelationId = correlationId,
                Message = "clientId, clientSecret, and apiKey are required.",
            };
        }

        var rail = request.Rail?.Trim().ToLowerInvariant() switch
        {
            "sandbox" or "sbx" => StandardBankRail.Sandbox,
            "h2h" or "hosttohost" or "host-to-host" => StandardBankRail.H2H,
            _ => StandardBankRail.Production,
        };
        var prefix = StandardBankApiCredentialResolver.AliasPrefix(rail);
        var defaultBaseUrl = rail switch
        {
            StandardBankRail.Sandbox => "https://sandbox.standardbank.bank.korenet.cloud",
            StandardBankRail.H2H => "https://standardbank.bank.korenet.cloud",
            _ => "https://api.standardbank.co.za/open-banking/v3.1",
        };

        var vaultName = ResolveKeyVaultName();
        var vaultUrl = _configuration["Azure:KeyVault:Url"]
            ?? $"https://{vaultName}.vault.azure.net";

        var stored = new List<string>();
        if (!StandardBankKeyVaultCredentialFactory.TryCreate(
                _configuration,
                out var credential,
                out var credentialReason))
        {
            return new StandardBankPortalCredentialStoreResult
            {
                Success = false,
                CorrelationId = correlationId,
                KeyVaultName = vaultName,
                Message = $"Dedicated Standard Bank managed identity is unavailable: {credentialReason}",
            };
        }

        try
        {
            var client = new SecretClient(new Uri(vaultUrl), credential);
            await client.SetSecretAsync($"{prefix}-CLIENT-ID", request.ClientId.Trim(), cancellationToken);
            stored.Add($"{prefix}-CLIENT-ID");
            await client.SetSecretAsync($"{prefix}-CLIENT-SECRET", request.ClientSecret.Trim(), cancellationToken);
            stored.Add($"{prefix}-CLIENT-SECRET");
            await client.SetSecretAsync($"{prefix}-API-KEY", request.ApiKey.Trim(), cancellationToken);
            stored.Add($"{prefix}-API-KEY");

            var baseUrl = string.IsNullOrWhiteSpace(request.BaseUrl)
                ? defaultBaseUrl
                : request.BaseUrl.Trim().TrimEnd('/');
            await client.SetSecretAsync($"{prefix}-API-BASE-URL", baseUrl, cancellationToken);
            stored.Add($"{prefix}-API-BASE-URL");

            if (!string.IsNullOrWhiteSpace(request.ApNumber))
            {
                await client.SetSecretAsync($"{prefix}-AP-NUMBER", request.ApNumber.Trim(), cancellationToken);
                stored.Add($"{prefix}-AP-NUMBER");
            }
            if (!string.IsNullOrWhiteSpace(request.TopologyReference))
            {
                await client.SetSecretAsync($"{prefix}-TOPOLOGY-REFERENCE", request.TopologyReference.Trim(), cancellationToken);
                stored.Add($"{prefix}-TOPOLOGY-REFERENCE");
            }
            if (!string.IsNullOrWhiteSpace(request.CfAccessClientId))
            {
                await client.SetSecretAsync($"{prefix}-CF-ACCESS-CLIENT-ID", request.CfAccessClientId.Trim(), cancellationToken);
                stored.Add($"{prefix}-CF-ACCESS-CLIENT-ID");
            }
            if (!string.IsNullOrWhiteSpace(request.CfAccessClientSecret))
            {
                await client.SetSecretAsync($"{prefix}-CF-ACCESS-CLIENT-SECRET", request.CfAccessClientSecret.Trim(), cancellationToken);
                stored.Add($"{prefix}-CF-ACCESS-CLIENT-SECRET");
            }
            if (!string.IsNullOrWhiteSpace(request.ClientCertificatePem))
            {
                await client.SetSecretAsync($"{prefix}-CLIENT-CERT-PEM", request.ClientCertificatePem, cancellationToken);
                stored.Add($"{prefix}-CLIENT-CERT-PEM");
            }
        }
        catch (RequestFailedException ex) when (
            ex.Status == 409
            && string.Equals(ex.ErrorCode, "Conflict", StringComparison.OrdinalIgnoreCase))
        {
            _logger.LogWarning(
                ex,
                "Standard Bank credential alias is soft-deleted. CorrelationId={CorrelationId} Rail={Rail} Vault={Vault}",
                correlationId,
                rail,
                vaultName);
            return new StandardBankPortalCredentialStoreResult
            {
                Success = false,
                CorrelationId = correlationId,
                KeyVaultName = vaultName,
                Message = $"The {rail} credential alias is soft-deleted in Key Vault and must be recovered or replaced before reuse.",
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(
                ex,
                "Standard Bank portal credential store failed. CorrelationId={CorrelationId} Rail={Rail} Vault={Vault}",
                correlationId,
                rail,
                vaultName);
            return new StandardBankPortalCredentialStoreResult
            {
                Success = false,
                CorrelationId = correlationId,
                KeyVaultName = vaultName,
                Message = "Failed to store credentials in Key Vault. Review the audited server error for this correlation ID.",
            };
        }

        await _auditTrail.LogAsync("STANDARD_BANK_PORTAL_CREDENTIALS_STORED", new
        {
            correlationId,
            rail = rail.ToString().ToLowerInvariant(),
            keyVaultName = vaultName,
            storedSecretNames = stored,
            operatorEmail = operatorEmail ?? "portal-upload",
            timestamp = DateTime.UtcNow,
        });

        var status = await GetStatusAsync(cancellationToken);
        return new StandardBankPortalCredentialStoreResult
        {
            Success = true,
            CorrelationId = correlationId,
            KeyVaultName = vaultName,
            StoredSecretNames = stored.ToArray(),
            Message = $"Standard Bank {rail} credentials stored in Key Vault.",
            Status = status,
        };
    }

    private string ResolveKeyVaultName() =>
        _configuration["Azure:KeyVault:Name"]
        ?? _configuration["KeyVault:Name"]
        ?? "koreconfigsa";
}
