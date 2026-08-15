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
        var service = new AbnAmroApiService(
            configuration,
            new StaticCredentialProvider(ConfiguredSandboxCredentials()),
            transport,
            Mock.Of<IEventPublisher>(),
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
    };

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
