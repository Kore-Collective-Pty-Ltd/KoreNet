using System.Security.Cryptography;
using System.Security.Cryptography.X509Certificates;
using Common.Fabric.Audit;
using KoreNet.API.Messaging;
using KoreNet.API.Services.AbnAmro;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using Xunit;

namespace KoreNet.API.Tests;

public sealed class AbnAmroAccountInformationCredentialTests
{
    [Fact]
    public void SecretNames_AreIsolatedFromPaymentProductAndAcrossRails()
    {
        var paymentProduction = AbnAmroApiCredentialResolver.SecretNames(
            AbnAmroRail.Production);
        var accountProduction =
            AbnAmroAccountInformationCredentialResolver.SecretNames(
                AbnAmroRail.Production);
        var accountSandbox =
            AbnAmroAccountInformationCredentialResolver.SecretNames(
                AbnAmroRail.Sandbox);

        Assert.All(
            accountProduction,
            name => Assert.StartsWith(
                "ABN-AMRO-ACCOUNT-INFORMATION-",
                name,
                StringComparison.Ordinal));
        Assert.All(
            accountSandbox,
            name => Assert.StartsWith(
                "ABN-AMRO-SANDBOX-ACCOUNT-INFORMATION-",
                name,
                StringComparison.Ordinal));
        Assert.Empty(paymentProduction.Intersect(accountProduction, StringComparer.Ordinal));
        Assert.Empty(accountProduction.Intersect(accountSandbox, StringComparer.Ordinal));
    }

    [Theory]
    [InlineData("direct", AbnAmroAccountInformationAccessMode.Direct)]
    [InlineData("bankconnection", AbnAmroAccountInformationAccessMode.BankConnection)]
    [InlineData("bank-connection", AbnAmroAccountInformationAccessMode.BankConnection)]
    public void ParseAccessMode_SelectsExpectedMode(
        string value,
        AbnAmroAccountInformationAccessMode expected)
    {
        Assert.Equal(
            expected,
            AbnAmroAccountInformationCredentialResolver.ParseAccessMode(value));
    }

    [Fact]
    public void ScopeMatchesMode_RequiresExactReadOnlyProductScopes()
    {
        Assert.True(AbnAmroAccountInformationCredentialResolver.ScopeMatchesMode(
            "account:transaction:read account:details:read account:balance:read",
            AbnAmroAccountInformationAccessMode.Direct));
        Assert.False(AbnAmroAccountInformationCredentialResolver.ScopeMatchesMode(
            "account:transaction:read payment:unsigned:write",
            AbnAmroAccountInformationAccessMode.Direct));
        Assert.False(AbnAmroAccountInformationCredentialResolver.ScopeMatchesMode(
            AbnAmroAccountInformationCredentialResolver.DirectScope,
            AbnAmroAccountInformationAccessMode.BankConnection));
    }

    [Fact]
    public async Task Store_WrongConfirmationOrEndpoint_DoesNotPersist()
    {
        var provider = new RecordingCredentialProvider();
        var service = CreateService(provider);
        var request = ValidRequest();
        request.ConfirmationPhrase = "CONFIRM";

        var wrongConfirmation = await service.StoreAsync(request, "operator@example.test");
        request.ConfirmationPhrase =
            AbnAmroAccountInformationCredentialsService.ConfirmationPhraseRequired;
        request.BaseUrl = "https://attacker.example.test";
        var wrongEndpoint = await service.StoreAsync(request, "operator@example.test");

        Assert.False(wrongConfirmation.Success);
        Assert.Contains("Confirmation phrase", wrongConfirmation.Message, StringComparison.Ordinal);
        Assert.False(wrongEndpoint.Success);
        Assert.Contains("official ABN AMRO endpoints", wrongEndpoint.Message, StringComparison.Ordinal);
        Assert.Equal(0, provider.StoreCalls);
    }

    [Fact]
    public async Task Store_UnknownRailOrAccessMode_DoesNotDefaultToProductionOrDirect()
    {
        var provider = new RecordingCredentialProvider();
        var service = CreateService(provider);
        var request = ValidRequest();
        request.Rail = "sandbx";

        var badRail = await service.StoreAsync(request, "operator@example.test");
        request.Rail = "sandbox";
        request.AccessMode = "unknown";
        var badMode = await service.StoreAsync(request, "operator@example.test");

        Assert.False(badRail.Success);
        Assert.Contains("explicitly sandbox or production", badRail.Message, StringComparison.Ordinal);
        Assert.False(badMode.Success);
        Assert.Contains("direct or bankconnection", badMode.Message, StringComparison.Ordinal);
        Assert.Equal(0, provider.StoreCalls);
    }

    [Fact]
    public async Task Store_WriteScopeOrWrongModeScope_DoesNotPersist()
    {
        var provider = new RecordingCredentialProvider();
        var service = CreateService(provider);
        var request = ValidRequest();
        request.Scope = "account:transaction:read payment:unsigned:write";

        var writeScope = await service.StoreAsync(request, "operator@example.test");
        request.AccessMode = "bankconnection";
        request.Scope = AbnAmroAccountInformationCredentialResolver.DirectScope;
        var wrongModeScope = await service.StoreAsync(request, "operator@example.test");

        Assert.False(writeScope.Success);
        Assert.False(wrongModeScope.Success);
        Assert.Equal(0, provider.StoreCalls);
    }

    [Fact]
    public async Task Store_ValidSandboxCredentialsPersistsDedicatedNamesAndReportsReady()
    {
        var provider = new RecordingCredentialProvider();
        var audit = new Mock<IAuditTrail>();
        var service = CreateService(provider, audit.Object);

        var result = await service.StoreAsync(ValidRequest(), "operator@example.test");

        Assert.True(result.Success);
        Assert.Equal("sandbox", result.Rail);
        Assert.Equal("direct", result.AccessMode);
        Assert.Equal(1, provider.StoreCalls);
        Assert.True(result.Status.Sandbox.FullyConfigured);
        Assert.False(result.Status.Production.FullyConfigured);
        Assert.All(
            result.StoredSecretNames,
            name => Assert.StartsWith(
                "ABN-AMRO-SANDBOX-ACCOUNT-INFORMATION-",
                name,
                StringComparison.Ordinal));
        Assert.DoesNotContain(
            result.StoredSecretNames,
            name => name.Contains("CLIENT-SECRET", StringComparison.Ordinal));
        audit.Verify(trail => trail.LogAsync(
            "ABN_AMRO_ACCOUNT_INFORMATION_CREDENTIALS_STORED",
            It.IsAny<object>()), Times.Once);
    }

    [Fact]
    public async Task Status_ReportsNamesAndFlagsWithoutSecretValues()
    {
        var provider = new RecordingCredentialProvider();
        var service = CreateService(provider);

        var status = await service.GetStatusAsync();

        Assert.False(status.AnyRailConfigured);
        Assert.False(status.Production.ClientIdConfigured);
        Assert.False(status.Sandbox.ApiKeyConfigured);
        Assert.Contains(
            "ABN-AMRO-ACCOUNT-INFORMATION-CLIENT-ID",
            status.Production.SecretNames);
        Assert.Contains(
            "ABN-AMRO-SANDBOX-ACCOUNT-INFORMATION-API-KEY",
            status.Sandbox.SecretNames);
    }

    private static AbnAmroAccountInformationCredentialsService CreateService(
        RecordingCredentialProvider provider,
        IAuditTrail? auditTrail = null)
    {
        var configuration = new ConfigurationBuilder().AddInMemoryCollection().Build();
        return new AbnAmroAccountInformationCredentialsService(
            configuration,
            provider,
            auditTrail ?? Mock.Of<IAuditTrail>(),
            Mock.Of<IEventPublisher>(),
            NullLogger<AbnAmroAccountInformationCredentialsService>.Instance);
    }

    private static AbnAmroAccountInformationCredentialStoreRequest ValidRequest()
    {
        const string password = "test-password";
        return new AbnAmroAccountInformationCredentialStoreRequest
        {
            ClientId = "account-information-client",
            ApiKey = "account-information-api-key",
            Rail = "sandbox",
            AccessMode = "direct",
            Scope = AbnAmroAccountInformationCredentialResolver.DirectScope,
            TransportCertificateBase64 = CreateClientCertificate(password),
            TransportCertificatePassword = password,
            ConfirmationPhrase =
                AbnAmroAccountInformationCredentialsService.ConfirmationPhraseRequired,
            CorrelationId = "credential-test-001",
        };
    }

    private static string CreateClientCertificate(string password)
    {
        using var key = RSA.Create(2048);
        var request = new CertificateRequest(
            "CN=ABN AMRO Account Information Test",
            key,
            HashAlgorithmName.SHA256,
            RSASignaturePadding.Pkcs1);
        var usages = new OidCollection
        {
            new("1.3.6.1.5.5.7.3.2"),
        };
        request.CertificateExtensions.Add(
            new X509EnhancedKeyUsageExtension(usages, critical: true));
        request.CertificateExtensions.Add(
            new X509KeyUsageExtension(
                X509KeyUsageFlags.DigitalSignature,
                critical: true));
        using var certificate = request.CreateSelfSigned(
            DateTimeOffset.UtcNow.AddDays(-1),
            DateTimeOffset.UtcNow.AddDays(30));
        return Convert.ToBase64String(
            certificate.Export(X509ContentType.Pkcs12, password));
    }

    private sealed class RecordingCredentialProvider
        : IAbnAmroAccountInformationCredentialProvider
    {
        private readonly Dictionary<AbnAmroRail, AbnAmroAccountInformationCredentialSnapshot>
            _snapshots = new()
            {
                [AbnAmroRail.Production] = Empty(AbnAmroRail.Production),
                [AbnAmroRail.Sandbox] = Empty(AbnAmroRail.Sandbox),
            };

        public int StoreCalls { get; private set; }

        public Task<AbnAmroAccountInformationCredentialSnapshot> GetAsync(
            AbnAmroRail rail,
            CancellationToken cancellationToken = default) =>
            Task.FromResult(_snapshots[rail]);

        public Task<string[]> StoreAsync(
            AbnAmroRail rail,
            string clientId,
            string apiKey,
            string baseUrl,
            string authUrl,
            AbnAmroAccountInformationAccessMode accessMode,
            string scope,
            string transportCertificateBase64,
            string? transportCertificatePassword,
            CancellationToken cancellationToken = default)
        {
            StoreCalls++;
            _snapshots[rail] = new AbnAmroAccountInformationCredentialSnapshot(
                clientId,
                apiKey,
                baseUrl,
                authUrl,
                accessMode,
                scope,
                transportCertificateBase64,
                transportCertificatePassword);
            return Task.FromResult(
                AbnAmroAccountInformationCredentialResolver.SecretNames(rail)
                    .Where(name =>
                        !name.EndsWith("-TRANSPORT-CERTIFICATE-PASSWORD", StringComparison.Ordinal)
                        || !string.IsNullOrWhiteSpace(transportCertificatePassword))
                    .ToArray());
        }

        public void Invalidate(AbnAmroRail rail)
        {
        }

        private static AbnAmroAccountInformationCredentialSnapshot Empty(
            AbnAmroRail rail) => new(
                null,
                null,
                AbnAmroAccountInformationCredentialResolver.ResolveBaseUrl(
                    new ConfigurationBuilder().Build(),
                    rail),
                AbnAmroAccountInformationCredentialResolver.ResolveAuthUrl(
                    new ConfigurationBuilder().Build(),
                    rail),
                AbnAmroAccountInformationAccessMode.Direct,
                AbnAmroAccountInformationCredentialResolver.DirectScope,
                null,
                null);
    }
}