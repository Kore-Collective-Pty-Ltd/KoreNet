using Fabric.Data.Data.Models;
using KoreNet.API.Services;
using KoreNet.API.Services.AbnAmro;
using KoreNet.API.Messaging;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using System.IO.Compression;
using System.Net;
using System.Text;
using System.Text.Json;
using Xunit;

namespace KoreNet.API.Tests;

public sealed class AbnAmroIso20022Tests
{
    private const string Pain001 = "<?xml version=\"1.0\" encoding=\"UTF-8\"?><Document xmlns=\"urn:iso:std:iso:20022:tech:xsd:pain.001.001.09\"><CstmrCdtTrfInitn /></Document>";

    [Theory]
    [InlineData(null, AbnAmroRail.Production)]
    [InlineData("production", AbnAmroRail.Production)]
    [InlineData("sandbox", AbnAmroRail.Sandbox)]
    [InlineData("SANDBOX", AbnAmroRail.Sandbox)]
    public void ParseRail_SelectsExpectedRail(string? value, AbnAmroRail expected)
    {
        Assert.Equal(expected, AbnAmroApiCredentialResolver.ParseRail(value));
    }

    [Fact]
    public void SecretNames_IsolatesProductionAndSandbox()
    {
        var production = AbnAmroApiCredentialResolver.SecretNames(AbnAmroRail.Production);
        var sandbox = AbnAmroApiCredentialResolver.SecretNames(AbnAmroRail.Sandbox);

        Assert.All(production, name => Assert.StartsWith("ABN-AMRO-", name, StringComparison.Ordinal));
        Assert.All(sandbox, name => Assert.StartsWith("ABN-AMRO-SANDBOX-", name, StringComparison.Ordinal));
        Assert.Empty(production.Intersect(sandbox, StringComparer.Ordinal));
    }

    [Fact]
    public async Task Initiate_WhenLiveGateDisabled_DoesNotTransmit()
    {
        var configuration = new ConfigurationBuilder().AddInMemoryCollection().Build();
        var service = new AbnAmroApiService(
            configuration,
            new StaticCredentialProvider(),
            new FailIfCalledTransport(),
            Mock.Of<IEventPublisher>(),
            Mock.Of<ITreasuryReservationService>(),
            NullLogger<AbnAmroApiService>.Instance);

        var result = await service.InitiateAsync(new AbnAmroIso20022InitiationRequest
        {
            RequestId = Guid.NewGuid().ToString(),
            FileName = "PAYMENT001.xml",
            Pain001Xml = "<Document />",
        });

        Assert.False(result.Success);
        Assert.False(result.Transmitted);
        Assert.Contains("disabled", result.Error, StringComparison.OrdinalIgnoreCase);
    }

    [Fact]
    public async Task InitiateSandbox_UsesBusinessAccountPaymentContract()
    {
        var configuration = new ConfigurationBuilder()
            .AddInMemoryCollection(new Dictionary<string, string?>
            {
                ["AbnAmroApi:sandbox:Live"] = "true",
            })
            .Build();
        var transport = new RecordingTransport(
            Json(HttpStatusCode.OK, "{\"access_token\":\"sandbox-token\",\"expires_in\":7199}"),
            Json(HttpStatusCode.Created, "{\"accountNumber\":\"NL12ABNA9999876523\",\"paymentId\":\"FCF000001414BC80\"}"));
        var reservations = new Mock<ITreasuryReservationService>();
        reservations
            .Setup(r => r.PrepareReservationAsync(It.IsAny<PrepareReservationCommand>(), It.IsAny<CancellationToken>()))
            .ReturnsAsync(PreparedReservation());
        var service = new AbnAmroApiService(
            configuration,
            new StaticCredentialProvider(ConfiguredSandboxCredentials()),
            transport,
            Mock.Of<IEventPublisher>(),
            reservations.Object,
            NullLogger<AbnAmroApiService>.Instance);

        var result = await service.InitiateAsync(SandboxRequest());

        Assert.True(result.Success);
        Assert.True(result.Transmitted);
        Assert.Equal("FCF000001414BC80", result.BankPaymentId);
        Assert.Equal(2, transport.Requests.Count);

        var tokenRequest = transport.Requests[0];
        Assert.Equal("https://auth-mtls-sandbox.abnamro.com/as/token.oauth2", tokenRequest.Uri);
        Assert.Contains("grant_type=client_credentials", tokenRequest.Body);
        Assert.Contains("client_id=test_client", tokenRequest.Body);
        Assert.Contains("scope=payment%3Aunsigned%3Awrite+payment%3Astatus%3Aread", tokenRequest.Body);
        Assert.DoesNotContain("client_secret", tokenRequest.Body, StringComparison.OrdinalIgnoreCase);

        var paymentRequest = transport.Requests[1];
        Assert.Equal("https://api-sandbox.abnamro.com/v1/customer-api/payments", paymentRequest.Uri);
        Assert.Equal("sandbox-api-key", paymentRequest.Headers["API-Key"]);
        Assert.Equal(SandboxRequest().RequestId, paymentRequest.Headers["X-Request-Id"]);

        using var payload = JsonDocument.Parse(paymentRequest.Body);
        Assert.Equal("PAYMENT001.xml", payload.RootElement.GetProperty("fileName").GetString());
        Assert.Equal(Pain001, Decompress(payload.RootElement.GetProperty("fileData").GetString()!));
    }

    [Fact]
    public async Task InitiateProduction_IsAlwaysBlockedBeforeTransport()
    {
        var configuration = new ConfigurationBuilder().AddInMemoryCollection().Build();
        var transport = new RecordingTransport();
        var events = new Mock<IEventPublisher>();
        var service = new AbnAmroApiService(
            configuration,
            new StaticCredentialProvider(ConfiguredSandboxCredentials()),
            transport,
            events.Object,
            Mock.Of<ITreasuryReservationService>(),
            NullLogger<AbnAmroApiService>.Instance);
        var request = SandboxRequest();
        request.Rail = "production";

        var result = await service.InitiateAsync(request);

        Assert.False(result.Success);
        Assert.False(result.Transmitted);
        Assert.Contains("approved runbook executor", result.Error, StringComparison.OrdinalIgnoreCase);
        Assert.Empty(transport.Requests);
        events.Verify(publisher => publisher.PublishAsync(
            "korenet-compliance-errors",
            It.IsAny<object>(),
            It.IsAny<CancellationToken>()), Times.Once);
    }

    [Fact]
    public async Task InitiateSandbox_WithWrongRunbookPhrase_DoesNotTransmit()
    {
        var configuration = new ConfigurationBuilder()
            .AddInMemoryCollection(new Dictionary<string, string?>
            {
                ["AbnAmroApi:sandbox:Live"] = "true",
            })
            .Build();
        var transport = new RecordingTransport();
        var service = new AbnAmroApiService(
            configuration,
            new StaticCredentialProvider(ConfiguredSandboxCredentials()),
            transport,
            Mock.Of<IEventPublisher>(),
            Mock.Of<ITreasuryReservationService>(),
            NullLogger<AbnAmroApiService>.Instance);
        var request = SandboxRequest();
        request.ConfirmationPhrase = "CONFIRM";

        var result = await service.InitiateAsync(request);

        Assert.False(result.Success);
        Assert.False(result.Transmitted);
        Assert.Empty(transport.Requests);
    }

    [Fact]
    public async Task InitiateSandbox_WithUnregisteredRunbookId_DoesNotTransmit()
    {
        var configuration = new ConfigurationBuilder()
            .AddInMemoryCollection(new Dictionary<string, string?>
            {
                ["AbnAmroApi:sandbox:Live"] = "true",
            })
            .Build();
        var transport = new RecordingTransport();
        var service = new AbnAmroApiService(
            configuration,
            new StaticCredentialProvider(ConfiguredSandboxCredentials()),
            transport,
            Mock.Of<IEventPublisher>(),
            Mock.Of<ITreasuryReservationService>(),
            NullLogger<AbnAmroApiService>.Instance);
        var request = SandboxRequest();
        request.RunbookId = "RB-CALLER-CHOSEN-001";
        request.ConfirmationPhrase = "CONFIRM RUNBOOK EXECUTION: RB-CALLER-CHOSEN-001";

        var result = await service.InitiateAsync(request);

        Assert.False(result.Success);
        Assert.False(result.Transmitted);
        Assert.Empty(transport.Requests);
    }

    private static AbnAmroIso20022InitiationRequest SandboxRequest() => new()
    {
        RequestId = "bc69c490-9524-413f-971a-21f1aecd9fe5",
        FileName = "PAYMENT001.xml",
        Pain001Xml = Pain001,
        MessageType = "pain.001.001.09",
        Rail = "sandbox",
        RunbookId = "RB-ABNAMRO-SANDBOX-TEST-001",
        ConfirmationPhrase = "CONFIRM RUNBOOK EXECUTION: RB-ABNAMRO-SANDBOX-TEST-001",
        SourceVaultId = "ABN-AMRO-EUR-VAULT-TREASURY",
        Amount = 100.01m,
        Currency = "EUR",
    };

    [Fact]
    public async Task Initiate_WithoutSourceVault_FailsClosedBeforeReservationAndTransport()
    {
        var configuration = new ConfigurationBuilder()
            .AddInMemoryCollection(new Dictionary<string, string?>
            {
                ["AbnAmroApi:sandbox:Live"] = "true",
            })
            .Build();
        var transport = new RecordingTransport();
        var reservations = new Mock<ITreasuryReservationService>(MockBehavior.Strict);
        var service = new AbnAmroApiService(
            configuration,
            new StaticCredentialProvider(ConfiguredSandboxCredentials()),
            transport,
            Mock.Of<IEventPublisher>(),
            reservations.Object,
            NullLogger<AbnAmroApiService>.Instance);
        var request = SandboxRequest();
        request.SourceVaultId = null;
        request.Amount = null;

        var result = await service.InitiateAsync(request);

        Assert.False(result.Success);
        Assert.False(result.Transmitted);
        Assert.Contains("sourceVaultId", result.Error, StringComparison.OrdinalIgnoreCase);
        Assert.Empty(transport.Requests);
        reservations.VerifyNoOtherCalls();
    }

    [Fact]
    public async Task Initiate_ReservesBeforeTransmitting()
    {
        var order = new List<string>();
        var configuration = new ConfigurationBuilder()
            .AddInMemoryCollection(new Dictionary<string, string?>
            {
                ["AbnAmroApi:sandbox:Live"] = "true",
            })
            .Build();
        var transport = new RecordingTransport(
            Json(HttpStatusCode.OK, "{\"access_token\":\"sandbox-token\",\"expires_in\":7199}"),
            Json(HttpStatusCode.Created, "{\"accountNumber\":\"NL12ABNA9999876523\",\"paymentId\":\"FCF000001414BC80\"}"));
        var reservations = new Mock<ITreasuryReservationService>();
        reservations
            .Setup(r => r.PrepareReservationAsync(It.IsAny<PrepareReservationCommand>(), It.IsAny<CancellationToken>()))
            .ReturnsAsync(PreparedReservation())
            .Callback(() => order.Add("reserve"));
        var service = new AbnAmroApiService(
            configuration,
            new StaticCredentialProvider(ConfiguredSandboxCredentials()),
            transport,
            Mock.Of<IEventPublisher>(),
            reservations.Object,
            NullLogger<AbnAmroApiService>.Instance);

        var result = await service.InitiateAsync(SandboxRequest());

        Assert.True(result.Success);
        Assert.Equal("RES-1", result.ReservationId);
        Assert.Equal(2, transport.Requests.Count);
        // The reserve callback ran before the first transport request was recorded.
        Assert.Equal(new[] { "reserve" }, order);
        reservations.Verify(r => r.PrepareReservationAsync(
            It.Is<PrepareReservationCommand>(c =>
                c.VaultId == "ABN-AMRO-EUR-VAULT-TREASURY"
                && c.Amount == 100.01m
                && c.Currency == "EUR"
                && c.IdempotencyKey == "abnamro-iso20022:sandbox:bc69c490-9524-413f-971a-21f1aecd9fe5"
                && c.Ttl > TimeSpan.FromHours(1)),
            It.IsAny<CancellationToken>()), Times.Once);
    }

    [Fact]
    public async Task Initiate_ReservationFailure_DoesNotTransmit()
    {
        var configuration = new ConfigurationBuilder()
            .AddInMemoryCollection(new Dictionary<string, string?>
            {
                ["AbnAmroApi:sandbox:Live"] = "true",
            })
            .Build();
        var transport = new RecordingTransport();
        var reservations = new Mock<ITreasuryReservationService>();
        reservations
            .Setup(r => r.PrepareReservationAsync(It.IsAny<PrepareReservationCommand>(), It.IsAny<CancellationToken>()))
            .ThrowsAsync(new InvalidOperationException("INSUFFICIENT_FUNDS"));
        var service = new AbnAmroApiService(
            configuration,
            new StaticCredentialProvider(ConfiguredSandboxCredentials()),
            transport,
            Mock.Of<IEventPublisher>(),
            reservations.Object,
            NullLogger<AbnAmroApiService>.Instance);

        var result = await service.InitiateAsync(SandboxRequest());

        Assert.False(result.Success);
        Assert.False(result.Transmitted);
        Assert.Empty(transport.Requests);
    }

    [Fact]
    public async Task Initiate_BankRejection_ReleasesTheReservation()
    {
        var configuration = new ConfigurationBuilder()
            .AddInMemoryCollection(new Dictionary<string, string?>
            {
                ["AbnAmroApi:sandbox:Live"] = "true",
            })
            .Build();
        var transport = new RecordingTransport(
            Json(HttpStatusCode.OK, "{\"access_token\":\"sandbox-token\",\"expires_in\":7199}"),
            Json(HttpStatusCode.BadRequest, "{\"error\":\"rejected\"}"));
        var reservations = new Mock<ITreasuryReservationService>();
        reservations
            .Setup(r => r.PrepareReservationAsync(It.IsAny<PrepareReservationCommand>(), It.IsAny<CancellationToken>()))
            .ReturnsAsync(PreparedReservation());
        var service = new AbnAmroApiService(
            configuration,
            new StaticCredentialProvider(ConfiguredSandboxCredentials()),
            transport,
            Mock.Of<IEventPublisher>(),
            reservations.Object,
            NullLogger<AbnAmroApiService>.Instance);

        var result = await service.InitiateAsync(SandboxRequest());

        Assert.False(result.Success);
        Assert.True(result.Transmitted);
        reservations.Verify(
            r => r.ReleaseReservationAsync("RES-1", It.IsAny<string>(), It.IsAny<CancellationToken>()),
            Times.Once);
        reservations.Verify(
            r => r.CommitReservationAsync(It.IsAny<string>(), It.IsAny<string>(), It.IsAny<CancellationToken>()),
            Times.Never);
    }

    [Theory]
    [InlineData("REJECTED", null, false)]
    [InlineData("RJCT", "bank refused", false)]
    [InlineData("SETTLED", null, true)]
    [InlineData("EXECUTED", null, true)]
    [InlineData("ACCC", null, true)]
    [InlineData("REGISTERED_FOR_AUTHORIZATION", null, null)]
    public async Task GetStatus_TerminalStatus_ResolvesReservation(
        string bankStatus, string? reason, bool? expectCommit)
    {
        var configuration = new ConfigurationBuilder()
            .AddInMemoryCollection(new Dictionary<string, string?>
            {
                ["AbnAmroApi:sandbox:Live"] = "true",
            })
            .Build();
        var paymentId = "FCF000001414BC80";
        var transport = new RecordingTransport(
            Json(HttpStatusCode.OK, "{\"access_token\":\"sandbox-token\",\"expires_in\":7199}"),
            Json(HttpStatusCode.Created, $"{{\"accountNumber\":\"NL12ABNA9999876523\",\"paymentId\":\"{paymentId}\"}}"),
            Json(HttpStatusCode.OK, $"{{\"status\":\"{bankStatus}\"{(reason is null ? string.Empty : $",\"reason\":\"{reason}\"")}}}"));
        var reservations = new Mock<ITreasuryReservationService>();
        reservations
            .Setup(r => r.PrepareReservationAsync(It.IsAny<PrepareReservationCommand>(), It.IsAny<CancellationToken>()))
            .ReturnsAsync(PreparedReservation());
        reservations
            .Setup(r => r.ReleaseReservationAsync(It.IsAny<string>(), It.IsAny<string>(), It.IsAny<CancellationToken>()))
            .ReturnsAsync((string id, string _, CancellationToken __) => new TreasuryReservation { ReservationId = id, Status = ReservationStatus.Released });
        reservations
            .Setup(r => r.CommitReservationAsync(It.IsAny<string>(), It.IsAny<string>(), It.IsAny<CancellationToken>()))
            .ReturnsAsync((string id, string _, CancellationToken __) => new TreasuryReservation { ReservationId = id, Status = ReservationStatus.Committed });
        var service = new AbnAmroApiService(
            configuration,
            new StaticCredentialProvider(ConfiguredSandboxCredentials()),
            transport,
            Mock.Of<IEventPublisher>(),
            reservations.Object,
            NullLogger<AbnAmroApiService>.Instance);

        var initiate = await service.InitiateAsync(SandboxRequest());
        Assert.True(initiate.Success);

        var status = await service.GetStatusAsync(paymentId, AbnAmroRail.Sandbox);

        Assert.True(status.Success);
        reservations.Verify(
            r => r.CommitReservationAsync("RES-1", It.IsAny<string>(), It.IsAny<CancellationToken>()),
            expectCommit == true ? Times.Once() : Times.Never());
        reservations.Verify(
            r => r.ReleaseReservationAsync("RES-1", It.IsAny<string>(), It.IsAny<CancellationToken>()),
            expectCommit == false ? Times.Once() : Times.Never());
    }

    private static PrepareReservationResult PreparedReservation() =>
        new(new TreasuryReservation
        {
            ReservationId = "RES-1",
            VaultId = "ABN-AMRO-EUR-VAULT-TREASURY",
            Currency = "EUR",
            Amount = 100.01m,
            Status = ReservationStatus.Reserved,
        }, false);

    private static AbnAmroCredentialSnapshot ConfiguredSandboxCredentials() => new(
        "test_client",
        null,
        "sandbox-api-key",
        AbnAmroApiCredentialResolver.DefaultSandboxBaseUrl,
        AbnAmroApiCredentialResolver.DefaultSandboxAuthUrl,
        AbnAmroApiCredentialResolver.DefaultScope,
        "test-pfx");

    private static HttpResponseMessage Json(HttpStatusCode statusCode, string body) => new(statusCode)
    {
        Content = new StringContent(body, Encoding.UTF8, "application/json"),
    };

    private static string Decompress(string base64)
    {
        using var input = new MemoryStream(Convert.FromBase64String(base64));
        using var gzip = new GZipStream(input, CompressionMode.Decompress);
        using var reader = new StreamReader(gzip, Encoding.UTF8);
        return reader.ReadToEnd();
    }

    private sealed class StaticCredentialProvider : IAbnAmroCredentialProvider
    {
        private readonly AbnAmroCredentialSnapshot _snapshot;

        public StaticCredentialProvider(AbnAmroCredentialSnapshot? snapshot = null)
        {
            _snapshot = snapshot ?? new AbnAmroCredentialSnapshot(
                "client",
                "secret",
                "api-key",
                "https://api.example.invalid");
        }

        public Task<AbnAmroCredentialSnapshot> GetAsync(
            AbnAmroRail rail,
            CancellationToken cancellationToken = default) =>
            Task.FromResult(_snapshot);

        public Task<string[]> StoreAsync(
            AbnAmroRail rail,
            string clientId,
            string? clientSecret,
            string apiKey,
            string baseUrl,
            string authUrl,
            string scope,
            string transportCertificateBase64,
            string? transportCertificatePassword,
            CancellationToken cancellationToken = default) =>
            throw new NotSupportedException();

        public void Invalidate(AbnAmroRail rail)
        {
        }
    }

    private sealed class FailIfCalledTransport : IAbnAmroMtlsTransport
    {
        public Task<HttpResponseMessage> SendAsync(
            AbnAmroRail rail,
            AbnAmroCredentialSnapshot credentials,
            HttpRequestMessage request,
            CancellationToken cancellationToken = default) =>
            throw new Xunit.Sdk.XunitException("mTLS transport must not be called while the live gate is disabled.");
    }

    private sealed class RecordingTransport(params HttpResponseMessage[] responses) : IAbnAmroMtlsTransport
    {
        private readonly Queue<HttpResponseMessage> _responses = new(responses);

        public List<RecordedRequest> Requests { get; } = [];

        public async Task<HttpResponseMessage> SendAsync(
            AbnAmroRail rail,
            AbnAmroCredentialSnapshot credentials,
            HttpRequestMessage request,
            CancellationToken cancellationToken = default)
        {
            var headers = request.Headers
                .ToDictionary(
                    header => header.Key,
                    header => string.Join(",", header.Value),
                    StringComparer.OrdinalIgnoreCase);
            Requests.Add(new RecordedRequest(
                request.RequestUri!.ToString(),
                headers,
                request.Content is null
                    ? string.Empty
                    : await request.Content.ReadAsStringAsync(cancellationToken)));

            return _responses.Count > 0
                ? _responses.Dequeue()
                : throw new Xunit.Sdk.XunitException("Unexpected ABN AMRO transport call.");
        }
    }

    private sealed record RecordedRequest(
        string Uri,
        Dictionary<string, string> Headers,
        string Body);
}
