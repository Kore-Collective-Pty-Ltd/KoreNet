using global::Common.Fabric.Audit;
using KoreNet.API.Messaging;

namespace KoreNet.API.Services.AbnAmro;

public sealed class AbnAmroPortalCredentialsService : IAbnAmroPortalCredentialsService
{
    public const string ConfirmationPhraseRequired = "CONFIRM ABN AMRO PORTAL CREDENTIALS";

    private readonly IConfiguration _configuration;
    private readonly IAbnAmroCredentialProvider _credentialProvider;
    private readonly ILogger<AbnAmroPortalCredentialsService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IEventPublisher _events;

    public AbnAmroPortalCredentialsService(
        IConfiguration configuration,
        IAbnAmroCredentialProvider credentialProvider,
        ILogger<AbnAmroPortalCredentialsService> logger,
        IAuditTrail auditTrail,
        IEventPublisher events)
    {
        _configuration = configuration;
        _credentialProvider = credentialProvider;
        _logger = logger;
        _auditTrail = auditTrail;
        _events = events;
    }

    public async Task<AbnAmroPortalCredentialStatus> GetStatusAsync(CancellationToken cancellationToken = default)
    {
        var production = await _credentialProvider.GetAsync(AbnAmroRail.Production, cancellationToken);
        var sandbox = await _credentialProvider.GetAsync(AbnAmroRail.Sandbox, cancellationToken);
        var status = new AbnAmroPortalCredentialStatus
        {
            ClientIdConfigured = Has(production.ClientId),
            ClientSecretConfigured = Has(production.ClientSecret),
            ApiKeyConfigured = Has(production.ApiKey),
            BaseUrlConfigured = Has(production.BaseUrl),
            AuthUrlConfigured = Has(production.AuthUrl),
            ScopeConfigured = Has(production.Scope),
            TransportCertificateConfigured = Has(production.TransportCertificateBase64),
            SandboxClientIdConfigured = Has(sandbox.ClientId),
            SandboxClientSecretConfigured = Has(sandbox.ClientSecret),
            SandboxApiKeyConfigured = Has(sandbox.ApiKey),
            SandboxBaseUrlConfigured = Has(sandbox.BaseUrl),
            SandboxAuthUrlConfigured = Has(sandbox.AuthUrl),
            SandboxScopeConfigured = Has(sandbox.Scope),
            SandboxTransportCertificateConfigured = Has(sandbox.TransportCertificateBase64),
            KeyVaultName = ResolveKeyVaultName(),
        };

        return status;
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

        if (!Has(request.ClientId) || !Has(request.ApiKey) || !Has(request.TransportCertificateBase64))
        {
            return Failure(correlationId, rail, vaultName,
            "clientId, apiKey and transportCertificateBase64 are all required.");
        }

        var baseUrl = Has(request.BaseUrl)
            ? request.BaseUrl!.Trim().TrimEnd('/')
            : AbnAmroApiCredentialResolver.ResolveBaseUrl(_configuration, rail);

        var authUrl = Has(request.AuthUrl)
            ? request.AuthUrl!.Trim()
            : AbnAmroApiCredentialResolver.ResolveAuthUrl(_configuration, rail);
        var scope = Has(request.Scope)
            ? request.Scope!.Trim()
            : AbnAmroApiCredentialResolver.DefaultScope;

        if (!IsExpectedEndpoint(baseUrl, AbnAmroApiCredentialResolver.ResolveBaseUrl(_configuration, rail))
            || !IsExpectedEndpoint(authUrl, AbnAmroApiCredentialResolver.ResolveAuthUrl(_configuration, rail)))
        {
            return Failure(correlationId, rail, vaultName,
                "baseUrl and authUrl must match the official ABN AMRO endpoints for the selected rail.");
        }

        try
        {
            using var certificate = new AbnAmroCredentialSnapshot(
                request.ClientId,
                request.ClientSecret,
                request.ApiKey,
                baseUrl,
                authUrl,
                scope,
                request.TransportCertificateBase64,
                request.TransportCertificatePassword).LoadTransportCertificate();
        }
        catch (InvalidOperationException ex)
        {
            return Failure(correlationId, rail, vaultName, ex.Message);
        }

        string[] stored;

        try
        {
            stored = await _credentialProvider.StoreAsync(
                rail,
                request.ClientId.Trim(),
                request.ClientSecret?.Trim(),
                request.ApiKey!.Trim(),
                baseUrl,
                authUrl,
                scope,
                request.TransportCertificateBase64.Trim(),
                request.TransportCertificatePassword,
                cancellationToken);
        }
        catch (Exception ex)
        {
            _logger.LogError(
                ex,
                "ABN AMRO portal credential store failed. CorrelationId={CorrelationId} Rail={Rail} Vault={Vault}",
                correlationId,
                rail,
                vaultName);
            await PublishVaultErrorAsync(correlationId, rail, vaultName, ex.Message);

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
            StoredSecretNames = stored,
            Message = $"ABN AMRO {AbnAmroApiCredentialResolver.RailName(rail)} credentials stored in Key Vault.",
            Status = status,
        };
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

    private static bool IsExpectedEndpoint(string value, string expected)
    {
        if (!Uri.TryCreate(value, UriKind.Absolute, out var parsed)
            || !Uri.TryCreate(expected, UriKind.Absolute, out var expectedUri)
            || parsed.Scheme != Uri.UriSchemeHttps)
        {
            return false;
        }

        return Uri.Compare(
            parsed,
            expectedUri,
            UriComponents.SchemeAndServer | UriComponents.Path,
            UriFormat.Unescaped,
            StringComparison.OrdinalIgnoreCase) == 0;
    }

    private async Task PublishVaultErrorAsync(
        string correlationId,
        AbnAmroRail rail,
        string vaultName,
        string message)
    {
        try
        {
            await _events.PublishAsync("korenet-vault-errors", new
            {
                correlationId,
                causationId = Guid.NewGuid().ToString(),
                timestampUtc = DateTimeOffset.UtcNow,
                eventType = "ABNAMRO_CREDENTIAL_STORE_FAILED",
                severity = "HIGH",
                component = "KoreNet.API.AbnAmroPortalCredentials",
                errorCode = "ABNAMRO_KEYVAULT_WRITE_FAILED",
                error = new { message },
                context = new
                {
                    rail = AbnAmroApiCredentialResolver.RailName(rail),
                    keyVaultName = vaultName,
                },
            }, CancellationToken.None);
        }
        catch (Exception publishException)
        {
            _logger.LogError(
                publishException,
                "ABN AMRO vault error publication failed. CorrelationId={CorrelationId}",
                correlationId);
        }
    }
}
