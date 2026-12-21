using global::Common.Fabric.Audit;
using KoreNet.API.Messaging;

namespace KoreNet.API.Services.AbnAmro;

public sealed class AbnAmroAccountInformationCredentialsService
    : IAbnAmroAccountInformationCredentialsService
{
    public const string ConfirmationPhraseRequired =
        "CONFIRM ABN AMRO ACCOUNT INFORMATION CREDENTIALS";

    private readonly IConfiguration _configuration;
    private readonly IAbnAmroAccountInformationCredentialProvider _provider;
    private readonly IAuditTrail _auditTrail;
    private readonly IEventPublisher _events;
    private readonly ILogger<AbnAmroAccountInformationCredentialsService> _logger;

    public AbnAmroAccountInformationCredentialsService(
        IConfiguration configuration,
        IAbnAmroAccountInformationCredentialProvider provider,
        IAuditTrail auditTrail,
        IEventPublisher events,
        ILogger<AbnAmroAccountInformationCredentialsService> logger)
    {
        _configuration = configuration;
        _provider = provider;
        _auditTrail = auditTrail;
        _events = events;
        _logger = logger;
    }

    public async Task<AbnAmroAccountInformationCredentialStatus> GetStatusAsync(
        CancellationToken cancellationToken = default)
    {
        var production = await _provider.GetAsync(
            AbnAmroRail.Production,
            cancellationToken);
        var sandbox = await _provider.GetAsync(
            AbnAmroRail.Sandbox,
            cancellationToken);
        return new AbnAmroAccountInformationCredentialStatus
        {
            Production = ToStatus(AbnAmroRail.Production, production),
            Sandbox = ToStatus(AbnAmroRail.Sandbox, sandbox),
            KeyVaultName = ResolveKeyVaultName(),
        };
    }

    public async Task<AbnAmroAccountInformationCredentialStoreResult> StoreAsync(
        AbnAmroAccountInformationCredentialStoreRequest request,
        string? operatorEmail,
        CancellationToken cancellationToken = default)
    {
        var correlationId = string.IsNullOrWhiteSpace(request.CorrelationId)
            ? Guid.NewGuid().ToString()
            : request.CorrelationId.Trim();
        if (!TryParseRail(request.Rail, out var rail))
        {
            return Failure(
                correlationId,
                AbnAmroRail.Sandbox,
                request.AccessMode,
                ResolveKeyVaultName(),
                "rail must be explicitly sandbox or production.");
        }

        if (!AbnAmroAccountInformationCredentialResolver.TryParseAccessMode(
            request.AccessMode,
            out var accessMode))
        {
            return Failure(
                correlationId,
                rail,
                request.AccessMode,
                ResolveKeyVaultName(),
                "accessMode must be direct or bankconnection.");
        }
        var accessModeName =
            AbnAmroAccountInformationCredentialResolver.AccessModeName(accessMode);
        var vaultName = ResolveKeyVaultName();
        if (!string.Equals(
            request.ConfirmationPhrase?.Trim(),
            ConfirmationPhraseRequired,
            StringComparison.Ordinal))
        {
            return Failure(
                correlationId,
                rail,
                accessModeName,
                vaultName,
                $"Confirmation phrase must be exactly: {ConfirmationPhraseRequired}");
        }

        if (string.IsNullOrWhiteSpace(request.ClientId)
            || string.IsNullOrWhiteSpace(request.ApiKey)
            || string.IsNullOrWhiteSpace(request.TransportCertificateBase64))
        {
            return Failure(
                correlationId,
                rail,
                accessModeName,
                vaultName,
                "clientId, apiKey and transportCertificateBase64 are all required.");
        }

        var expectedBaseUrl =
            AbnAmroAccountInformationCredentialResolver.ResolveBaseUrl(
                _configuration,
                rail);
        var expectedAuthUrl =
            AbnAmroAccountInformationCredentialResolver.ResolveAuthUrl(
                _configuration,
                rail);
        var baseUrl = string.IsNullOrWhiteSpace(request.BaseUrl)
            ? expectedBaseUrl
            : request.BaseUrl.Trim().TrimEnd('/');
        var authUrl = string.IsNullOrWhiteSpace(request.AuthUrl)
            ? expectedAuthUrl
            : request.AuthUrl.Trim();
        if (!IsExpectedEndpoint(baseUrl, expectedBaseUrl)
            || !IsExpectedEndpoint(authUrl, expectedAuthUrl))
        {
            return Failure(
                correlationId,
                rail,
                accessModeName,
                vaultName,
                "baseUrl and authUrl must match the official ABN AMRO endpoints for the selected rail.");
        }

        var scope = string.IsNullOrWhiteSpace(request.Scope)
            ? AbnAmroAccountInformationCredentialResolver.ScopeFor(accessMode)
            : request.Scope.Trim();
        if (!AbnAmroAccountInformationCredentialResolver.ScopeMatchesMode(
            scope,
            accessMode))
        {
            return Failure(
                correlationId,
                rail,
                accessModeName,
                vaultName,
                $"scope must contain exactly the approved {accessModeName} Business Account Insight read scopes.");
        }

        try
        {
            using var certificate = new AbnAmroCredentialSnapshot(
                request.ClientId,
                null,
                request.ApiKey,
                baseUrl,
                authUrl,
                scope,
                request.TransportCertificateBase64,
                request.TransportCertificatePassword).LoadTransportCertificate();
        }
        catch (InvalidOperationException ex)
        {
            return Failure(
                correlationId,
                rail,
                accessModeName,
                vaultName,
                ex.Message);
        }

        string[] stored;
        try
        {
            stored = await _provider.StoreAsync(
                rail,
                request.ClientId.Trim(),
                request.ApiKey.Trim(),
                baseUrl,
                authUrl,
                accessMode,
                scope,
                request.TransportCertificateBase64.Trim(),
                request.TransportCertificatePassword,
                cancellationToken);
        }
        catch (Exception ex)
        {
            _logger.LogError(
                ex,
                "ABN AMRO Account Information credential store failed. CorrelationId={CorrelationId} Rail={Rail} Vault={Vault}",
                correlationId,
                rail,
                vaultName);
            await PublishVaultErrorAsync(
                correlationId,
                rail,
                accessModeName,
                vaultName,
                ex.Message);
            return Failure(
                correlationId,
                rail,
                accessModeName,
                vaultName,
                "Failed to store Account Information credentials in Key Vault.");
        }

        await _auditTrail.LogAsync("ABN_AMRO_ACCOUNT_INFORMATION_CREDENTIALS_STORED", new
        {
            correlationId,
            rail = AbnAmroApiCredentialResolver.RailName(rail),
            accessMode = accessModeName,
            keyVaultName = vaultName,
            storedSecretNames = stored,
            operatorEmail = operatorEmail ?? "portal-upload",
            timestampUtc = DateTimeOffset.UtcNow,
        });
        var status = await GetStatusAsync(cancellationToken);
        return new AbnAmroAccountInformationCredentialStoreResult
        {
            Success = true,
            CorrelationId = correlationId,
            Rail = AbnAmroApiCredentialResolver.RailName(rail),
            AccessMode = accessModeName,
            KeyVaultName = vaultName,
            StoredSecretNames = stored,
            Message =
                $"ABN AMRO Account Information {AbnAmroApiCredentialResolver.RailName(rail)} credentials stored in Key Vault.",
            Status = status,
        };
    }

    private static AbnAmroAccountInformationRailCredentialStatus ToStatus(
        AbnAmroRail rail,
        AbnAmroAccountInformationCredentialSnapshot snapshot) => new()
        {
            Rail = AbnAmroApiCredentialResolver.RailName(rail),
            ClientIdConfigured = !string.IsNullOrWhiteSpace(snapshot.ClientId),
            ApiKeyConfigured = !string.IsNullOrWhiteSpace(snapshot.ApiKey),
            BaseUrlConfigured = Uri.TryCreate(snapshot.BaseUrl, UriKind.Absolute, out _),
            AuthUrlConfigured = Uri.TryCreate(snapshot.AuthUrl, UriKind.Absolute, out _),
            ScopeConfigured = !string.IsNullOrWhiteSpace(snapshot.Scope),
            ScopeValidForAccessMode =
                AbnAmroAccountInformationCredentialResolver.ScopeMatchesMode(
                    snapshot.Scope,
                    snapshot.AccessMode),
            TransportCertificateConfigured =
                !string.IsNullOrWhiteSpace(snapshot.TransportCertificateBase64),
            AccessMode =
                AbnAmroAccountInformationCredentialResolver.AccessModeName(
                    snapshot.AccessMode),
            SecretNames =
                AbnAmroAccountInformationCredentialResolver.SecretNames(rail),
        };

    private string ResolveKeyVaultName() =>
        _configuration["Azure:KeyVault:Name"]
        ?? Environment.GetEnvironmentVariable("KEYVAULT_NAME")
        ?? "koreconfigsa";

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

    private static bool TryParseRail(string? value, out AbnAmroRail rail)
    {
        if (string.Equals(value?.Trim(), "sandbox", StringComparison.OrdinalIgnoreCase))
        {
            rail = AbnAmroRail.Sandbox;
            return true;
        }

        if (string.Equals(value?.Trim(), "production", StringComparison.OrdinalIgnoreCase))
        {
            rail = AbnAmroRail.Production;
            return true;
        }

        rail = default;
        return false;
    }

    private static AbnAmroAccountInformationCredentialStoreResult Failure(
        string correlationId,
        AbnAmroRail rail,
        string accessMode,
        string vaultName,
        string message) => new()
        {
            Success = false,
            CorrelationId = correlationId,
            Rail = AbnAmroApiCredentialResolver.RailName(rail),
            AccessMode = accessMode,
            KeyVaultName = vaultName,
            Message = message,
        };

    private async Task PublishVaultErrorAsync(
        string correlationId,
        AbnAmroRail rail,
        string accessMode,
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
                eventType = "ABNAMRO_ACCOUNT_INFORMATION_CREDENTIAL_STORE_FAILED",
                severity = "HIGH",
                component = "KoreNet.API.AbnAmroAccountInformationCredentials",
                errorCode = "ABNAMRO_ACCOUNT_INFORMATION_KEYVAULT_WRITE_FAILED",
                error = new { message },
                context = new
                {
                    rail = AbnAmroApiCredentialResolver.RailName(rail),
                    accessMode,
                    keyVaultName = vaultName,
                },
            }, CancellationToken.None);
        }
        catch (Exception publishException)
        {
            _logger.LogError(
                publishException,
                "ABN AMRO Account Information vault error publication failed. CorrelationId={CorrelationId}",
                correlationId);
        }
    }
}