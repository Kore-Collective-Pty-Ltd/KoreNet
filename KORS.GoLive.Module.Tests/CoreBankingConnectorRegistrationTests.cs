using Common.Fabric.Audit;
using Common.Fabric.Security;
using System.Net;
using System.Text.Json;
using CoreBanking.Connectors.Module;
using CoreBanking.Connectors.Module.Abstractions;
using CoreBanking.Connectors.Module.Connectors;
using CoreBanking.Connectors.Module.Services;
using FluentAssertions;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using Xunit;

namespace KORS.GoLive.Module.Tests;

/// <summary>
/// Every connector constructor throws when its gateway URL is absent, so registration
/// is gated on configuration. These tests pin that gate: an unconfigured connector must
/// stay out of the container rather than break resolution for the configured ones.
/// </summary>
public class CoreBankingConnectorRegistrationTests
{
    [Theory]
    [InlineData("health")]
    [InlineData("api/v1/transactions/unknown/status")]
    [InlineData("api/v1/transactions/unknown/artifacts")]
    [InlineData("api/v1/nostro/unknown")]
    public async Task MissingProviderNeverFabricatesFinancialEvidence(string path)
    {
        var factory = new Mock<IHttpClientFactory>(MockBehavior.Strict);
        var service = new ConnectorObApiGatewayService(
            factory.Object, ConfigurationWith(),
            NullLogger<ConnectorObApiGatewayService>.Instance,
            Mock.Of<IConnectorInstitutionalCatalog>());

        var result = await service.ProxyGetAsync("TEST_CONNECTOR", path);

        result.StatusCode.Should().Be(HttpStatusCode.ServiceUnavailable);
        using var json = JsonDocument.Parse(result.Body);
        json.RootElement.GetProperty("success").GetBoolean().Should().BeFalse();
        json.RootElement.GetProperty("code").GetString().Should().Be("COREBANKING-EVIDENCE-UNAVAILABLE");
        json.RootElement.GetProperty("correlationId").GetString().Should().NotBeNullOrWhiteSpace();
        result.Body.Should().NotContain("POSTED");
        factory.VerifyNoOtherCalls();
    }

    private const string AvaloqGatewayKey = "CoreBanking:Avaloq:GatewayUrl";
    private sealed class ProviderHandler(Func<CancellationToken, Task<HttpResponseMessage>> respond) : HttpMessageHandler
    {
        protected override Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken cancellationToken)
            => respond(cancellationToken);
    }

    private static ConnectorObApiGatewayService WithProvider(HttpClient client,
        string upstreamBase = "https://provider.example.invalid")
    {
        var factory = new Mock<IHttpClientFactory>();
        factory.Setup(instance => instance.CreateClient(nameof(ConnectorObApiGatewayService))).Returns(client);
        return new ConnectorObApiGatewayService(factory.Object,
            ConfigurationWith(("CoreBanking:TEST_CONNECTOR:UpstreamGatewayUrl", upstreamBase)),
            NullLogger<ConnectorObApiGatewayService>.Instance);
    }

    [Theory]
    [InlineData("health", "<html>Login</html>")]
    [InlineData("health", "{\"status\":\"unhealthy\"}")]
    [InlineData("health", "{\"status\":\"healthy\",\"success\":false}")]
    [InlineData("health", "{\"status\":\"healthy\",\"Status\":\"unhealthy\"}")]
    [InlineData("health", "{\"status\":\"healthy\",\"success\":true,\"Success\":false}")]
    [InlineData("api/v1/transactions/TX-1/status", "true")]
    [InlineData("api/v1/transactions/TX-1/status", "{\"success\":true,\"transactionId\":\"TX-1\",\"postingState\":\"POSTED\",\"postedAmount\":10,\"PostedAmount\":20}")]
    [InlineData("api/v1/transactions/TX-1/status", "{\"success\":true,\"transactionId\":\"TX-1\",\"postingState\":\"PENDING\",\"metadata\":{\"reference\":\"a\",\"Reference\":\"b\"}}")]
    [InlineData("api/v1/transactions/TX-1/status", "{\"success\":true,\"transactionId\":\"TX-1\",\"postingState\":\"POSTED\",\"postedAmount\":\"NaN\"}")]
    [InlineData("api/v1/transactions/TX-1/artifacts", "[{\"artifactId\":\"ART-1\",\"artifactType\":\"CREDIT_ADVICE\",\"transactionId\":\"TX-1\",\"retrievedAt\":\"2026-09-12T00:00:00Z\",\"content\":\"not base64!\"}]")]
    [InlineData("api/v1/transactions/TX-1/artifacts", "[{\"artifactId\":\"ART-1\",\"artifactType\":\"CREDIT_ADVICE\",\"transactionId\":\"OTHER\",\"retrievedAt\":\"2026-09-12T00:00:00Z\",\"content\":\"dGVzdA==\"}]")]
    [InlineData("api/v1/accounts/discover", "null")]
    [InlineData("api/v1/accounts/discover", "[{}]")]
    [InlineData("api/v1/transactions/TX-1/status", "{\"success\":true,\"transactionId\":\"OTHER\",\"postingState\":\"POSTED\"}")]
    [InlineData("api/v1/transactions/TX-1/status", "{\"success\":true,\"transactionId\":\"TX-1\",\"postingState\":\"invented\"}")]
    [InlineData("api/v1/transactions/TX-1/artifacts", "[{}]")]
    [InlineData("api/v1/accounts/ACCOUNT-1/balance", "{\"success\":true,\"accountId\":\"ACCOUNT-1\"}")]
    [InlineData("api/v1/accounts/ACCOUNT-1/transactions", "[{}]")]
    [InlineData("api/v1/nostro/ACCOUNT-1", "{\"success\":true}")]
    public async Task InvalidProviderPayloadNeverBecomesEvidence(string path, string body)
    {
        CoreBankingReadPayloadValidator.IsValid(path, body).Should().BeFalse();
        using var client = new HttpClient(new ProviderHandler(_ => Task.FromResult(new HttpResponseMessage(HttpStatusCode.OK)
        {
            Content = new StringContent(body)
        })));
        var result = await WithProvider(client).ProxyGetAsync("TEST_CONNECTOR", path);
        result.StatusCode.Should().Be(HttpStatusCode.ServiceUnavailable);
        result.Body.Should().Contain("COREBANKING-EVIDENCE-UNAVAILABLE");
    }

    [Theory]
    [InlineData("health", "{\"status\":\"healthy\"}")]
    [InlineData("api/v1/accounts/discover", "[]")]
    [InlineData("api/v1/accounts/discover", "[{\"AccountId\":\"ACCOUNT-1\",\"AccountNumber\":\"TEST-ACCOUNT\",\"AccountType\":\"CURRENT\",\"Currency\":\"USD\",\"Status\":\"ACTIVE\"}]")]
    [InlineData("api/v1/accounts/ACCOUNT-1/transactions", "[{\"transactionId\":\"TX-1\",\"accountId\":\"ACCOUNT-1\",\"transactionType\":\"CREDIT\",\"amount\":123.45,\"currency\":\"USD\",\"valueDate\":\"2026-09-12T00:00:00Z\",\"bookingDate\":\"2026-09-12T00:00:00Z\",\"postingStatus\":\"PENDING\"}]")]
    [InlineData("api/v1/accounts/ACCOUNT-1/transactions", "[]")]
    [InlineData("api/v1/transactions/TX-1/artifacts", "[]")]
    [InlineData("api/v1/transactions/TX-1/status", "{\"success\":true,\"transactionId\":\"TX-1\",\"postingState\":\"PENDING\"}")]
    [InlineData("api/v1/transactions/TX-1/status", "{\"success\":false,\"transactionId\":\"TX-1\",\"postingState\":\"UNKNOWN\",\"errorMessage\":\"No record\"}")]
    [InlineData("api/v1/accounts/ACCOUNT-1/balance", "{\"success\":true,\"accountId\":\"ACCOUNT-1\",\"bookBalance\":0,\"availableBalance\":12.34,\"currency\":\"USD\",\"asOfDate\":\"2026-09-12T00:00:00Z\",\"lastUpdated\":\"2026-09-12T00:00:00Z\"}")]
    [InlineData("api/v1/nostro/ACCOUNT-1", "{\"success\":true,\"nostroAccountId\":\"ACCOUNT-1\",\"openingBalance\":0,\"closingBalance\":12.34,\"currency\":\"USD\",\"asOfDate\":\"2026-09-12T00:00:00Z\"}")]
    [InlineData("api/v1/transactions/TX-1/artifacts?type=CREDIT_ADVICE", "[{\"artifactId\":\"ART-1\",\"artifactType\":\"CREDIT_ADVICE\",\"transactionId\":\"TX-1\",\"retrievedAt\":\"2026-09-12T00:00:00Z\",\"content\":\"dGVzdA==\"}]")]
    public async Task ValidProviderReadIsPreserved(string path, string body)
    {
        CoreBankingReadPayloadValidator.IsValid(path, body).Should().BeTrue();
        using var client = new HttpClient(new ProviderHandler(_ => Task.FromResult(new HttpResponseMessage(HttpStatusCode.OK)
        {
            Content = new StringContent(body)
        })));
        var result = await WithProvider(client).ProxyGetAsync("TEST_CONNECTOR", path);
        result.StatusCode.Should().Be(HttpStatusCode.OK);
        result.Body.Should().Be(body);
    }

    [Fact]
    public async Task ProviderOutageReturnsUnavailable()
    {
        using var client = new HttpClient(new ProviderHandler(_ => throw new HttpRequestException("provider unavailable")));
        var result = await WithProvider(client).ProxyGetAsync("TEST_CONNECTOR", "api/v1/transactions/TX-1/status");
        result.StatusCode.Should().Be(HttpStatusCode.ServiceUnavailable);
    }

    [Theory]
    [InlineData(HttpStatusCode.Unauthorized)]
    [InlineData(HttpStatusCode.Forbidden)]
    [InlineData(HttpStatusCode.InternalServerError)]
    [InlineData(HttpStatusCode.Redirect)]
    [InlineData(HttpStatusCode.TemporaryRedirect)]
    public async Task ProviderHttpFailureNeverUsesSyntheticEvidence(HttpStatusCode status)
    {
        using var client = new HttpClient(new ProviderHandler(_ => Task.FromResult(new HttpResponseMessage(status)
        {
            Content = new StringContent("private provider diagnostics")
        })));
        var result = await WithProvider(client).ProxyGetAsync("TEST_CONNECTOR", "api/v1/transactions/TX-1/status");
        result.StatusCode.Should().Be(HttpStatusCode.ServiceUnavailable);
        result.Body.Should().NotContain("private provider diagnostics");
    }

    [Fact]
    public async Task ProviderTimeoutIsUnavailableRatherThanCallerCancellation()
    {
        using var client = new HttpClient(new ProviderHandler(_ => throw new TaskCanceledException("provider timed out")));
        var result = await WithProvider(client).ProxyGetAsync("TEST_CONNECTOR", "health");
        result.StatusCode.Should().Be(HttpStatusCode.ServiceUnavailable);
    }

    [Fact]
    public async Task CallerCancellationDoesNotReturnFallback()
    {
        using var cancellation = new CancellationTokenSource();
        using var client = new HttpClient(new ProviderHandler(token =>
        {
            cancellation.Cancel();
            token.ThrowIfCancellationRequested();
            throw new InvalidOperationException("Expected cancellation");
        }));
        var act = () => WithProvider(client).ProxyGetAsync("TEST_CONNECTOR", "health", cancellation.Token);
        await act.Should().ThrowAsync<OperationCanceledException>();
    }

    [Fact]
    public async Task MissingProviderStillReadsActualCatalogBalance()
    {
        var catalog = new Mock<IConnectorInstitutionalCatalog>(MockBehavior.Strict);
        var balance = new LedgerStateResult(true, "ACCOUNT-1", 123.45m, 100m, null, null,
            "USD", new DateTime(2026, 9, 12), new DateTime(2026, 9, 12));
        catalog.Setup(instance => instance.GetLedgerStateAsync("TEST_CONNECTOR", "ACCOUNT-1", null, It.IsAny<CancellationToken>()))
            .ReturnsAsync(balance);
        var service = new ConnectorObApiGatewayService(Mock.Of<IHttpClientFactory>(), ConfigurationWith(),
            NullLogger<ConnectorObApiGatewayService>.Instance, catalog.Object);

        var result = await service.ProxyGetAsync("TEST_CONNECTOR", "api/v1/accounts/ACCOUNT-1/balance");

        result.StatusCode.Should().Be(HttpStatusCode.OK);
        using var document = JsonDocument.Parse(result.Body);
        document.RootElement.GetProperty("bookBalance").GetDecimal().Should().Be(123.45m);
        catalog.Verify(instance => instance.GetLedgerStateAsync("TEST_CONNECTOR", "ACCOUNT-1", null, It.IsAny<CancellationToken>()), Times.Once);
        catalog.VerifyNoOtherCalls();
    }

    [Fact]
    public async Task AlreadyCancelledReadDoesNotAccessCatalog()
    {
        var catalog = new Mock<IConnectorInstitutionalCatalog>(MockBehavior.Strict);
        var service = new ConnectorObApiGatewayService(Mock.Of<IHttpClientFactory>(), ConfigurationWith(),
            NullLogger<ConnectorObApiGatewayService>.Instance, catalog.Object);
        var act = () => service.ProxyGetAsync("TEST_CONNECTOR", "api/v1/accounts/ACCOUNT-1/balance", new CancellationToken(true));
        await act.Should().ThrowAsync<OperationCanceledException>();
        catalog.VerifyNoOtherCalls();
    }

    [Theory]
    [InlineData("0", true)]
    [InlineData("-123.45", true)]
    [InlineData("1.2300e2", true)]
    [InlineData("1e-28", true)]
    [InlineData("0.10000000000000000000000000000", true)]
    [InlineData("79228162514264337593543950335", true)]
    [InlineData("-79228162514264337593543950335", true)]
    [InlineData("79228162514264337593543950336", false)]
    [InlineData("0.12345678901234567890123456789", false)]
    [InlineData("1e-29", false)]
    [InlineData("1e9999999999999999999999999999", false)]
    [InlineData("\"123.45\"", false)]
    [InlineData("\"NaN\"", false)]
    [InlineData("null", false)]
    public async Task ProviderAmountsMustBeExactlyRepresentable(string amount, bool valid)
    {
        var body = "{\"success\":false,\"accountId\":\"ACCOUNT-1\",\"bookBalance\":" + amount
            + ",\"availableBalance\":0,\"currency\":\"USD\",\"asOfDate\":\"2026-09-12T00:00:00Z\",\"lastUpdated\":\"2026-09-12T00:00:00Z\"}";
        const string path = "api/v1/accounts/ACCOUNT-1/balance";
        CoreBankingReadPayloadValidator.IsValid(path, body).Should().Be(valid);
        using var client = new HttpClient(new ProviderHandler(_ => Task.FromResult(new HttpResponseMessage(HttpStatusCode.OK)
        {
            Content = new StringContent(body)
        })));

        var result = await WithProvider(client).ProxyGetAsync("TEST_CONNECTOR", path);

        result.StatusCode.Should().Be(valid ? HttpStatusCode.OK : HttpStatusCode.ServiceUnavailable);
        if (valid) result.Body.Should().Be(body);
    }

    [Theory]
    [InlineData("2026-09-12T00:00:00Z", true)]
    [InlineData("2026-09-12T02:00:00+02:00", true)]
    [InlineData("2026-09-12T00:00:00.1234567-05:30", true)]
    [InlineData("2026-09-12T00:00:00.1234567Z", true)]
    [InlineData("2026-09-12T00:00:00.12345678Z", false)]
    [InlineData("2026-09-12T00:00:00.00000000Z", false)]
    [InlineData("2026-09-12T00:00:00", false)]
    [InlineData("2026-09-12", false)]
    [InlineData("2026-09-12T00:00:00-00:00", false)]
    [InlineData("2026-09-12T00:00:00+15:00", false)]
    [InlineData("2026-02-30T00:00:00Z", false)]
    public async Task ProviderTimestampsRequireOffsetAndExactTicks(string timestamp, bool valid)
    {
        var body = "{\"success\":false,\"transactionId\":\"TX-1\",\"postingState\":\"UNKNOWN\",\"postedAt\":\""
            + timestamp + "\"}";
        const string path = "api/v1/transactions/TX-1/status";
        CoreBankingReadPayloadValidator.IsValid(path, body).Should().Be(valid);
        using var client = new HttpClient(new ProviderHandler(_ => Task.FromResult(new HttpResponseMessage(HttpStatusCode.OK)
        {
            Content = new StringContent(body)
        })));

        var result = await WithProvider(client).ProxyGetAsync("TEST_CONNECTOR", path);

        result.StatusCode.Should().Be(valid ? HttpStatusCode.OK : HttpStatusCode.ServiceUnavailable);
        if (valid) result.Body.Should().Be(body);
    }

    [Theory]
    [InlineData("api/v1/transactions/TX-1/status", "{\"success\":false,\"transactionId\":\"TX-1\",\"postingState\":\"UNKNOWN\",\"postedAmount\":0.12345678901234567890123456789}")]
    [InlineData("api/v1/accounts/discover", "[{\"accountId\":\"ACCOUNT-1\",\"accountNumber\":\"TEST\",\"accountType\":\"CURRENT\",\"currency\":\"USD\",\"status\":\"ACTIVE\",\"availableBalance\":1e-29}]")]
    [InlineData("api/v1/accounts/discover", "[{\"accountId\":\"ACCOUNT-1\",\"accountNumber\":\"TEST\",\"accountType\":\"CURRENT\",\"currency\":\"USD\",\"status\":\"ACTIVE\",\"lastActivityDate\":\"2026-09-12\"}]")]
    [InlineData("api/v1/nostro/ACCOUNT-1", "{\"success\":true,\"nostroAccountId\":\"ACCOUNT-1\",\"openingBalance\":0,\"closingBalance\":0,\"currency\":\"USD\",\"asOfDate\":\"2026-09-12T00:00:00Z\",\"movements\":[{\"movementId\":\"M-1\",\"amount\":1e-29,\"direction\":\"CREDIT\",\"valueDate\":\"2026-09-12T00:00:00Z\"}]}")]
    [InlineData("api/v1/nostro/ACCOUNT-1", "{\"success\":true,\"nostroAccountId\":\"ACCOUNT-1\",\"openingBalance\":0,\"closingBalance\":0,\"currency\":\"USD\",\"asOfDate\":\"2026-09-12T00:00:00Z\",\"movements\":[{\"movementId\":\"M-1\",\"amount\":0,\"direction\":\"CREDIT\",\"valueDate\":\"2026-09-12T00:00:00\"}]}")]
    [InlineData("health", "{\"status\":\"healthy\",\"optional\":[{\"nested\":{\"value\":1,\"Value\":2}}]}")]
    [InlineData("health", "{\"status\":\"healthy\",\"optional\":{\"name\":1,\"n\\u0061me\":2}}")]
    public async Task OptionalAndNestedProviderFieldsCannotHideInvalidEvidence(string path, string body)
    {
        await InvalidProviderPayloadNeverBecomesEvidence(path, body);
    }

    [Theory]
    [InlineData("health", "{\"status\":\"healthy\",\"metadata\":{\"vendorField\":\"unchanged\"}}")]
    [InlineData("api/v1/transactions/TX-1/status", "{\"success\":false,\"transactionId\":\"TX-1\",\"postingState\":\"UNKNOWN\",\"postedAt\":null,\"postedAmount\":null}")]
    [InlineData("api/v1/nostro/ACCOUNT-1", "{\"success\":false,\"nostroAccountId\":\"ACCOUNT-1\",\"openingBalance\":-1,\"closingBalance\":0,\"currency\":\"USD\",\"asOfDate\":\"2026-09-12T00:00:00Z\",\"movements\":[]}")]
    public async Task ValidNegativeAndOptionalEvidenceIsPreserved(string path, string body)
    {
        await ValidProviderReadIsPreserved(path, body);
    }

    [Theory]
    [InlineData("https://other.example.invalid/health")]
    [InlineData("//other.example.invalid/health")]
    [InlineData("/health")]
    [InlineData("health#fragment")]
    [InlineData("health\r\nInjected: true")]
    [InlineData("api/v2/transactions/TX-1/status")]
    [InlineData("wrong/v1/transactions/TX-1/status")]
    [InlineData("api/v1/accounts//balance")]
    [InlineData("api/v1/accounts/../balance")]
    [InlineData("api/v1/accounts/%2e%2e/balance")]
    [InlineData("api/v1/accounts/ACCOUNT%2fOTHER/balance")]
    [InlineData("api/v1/accounts/ACCOUNT%5cOTHER/balance")]
    [InlineData("api/v1/accounts/%252e%252e/balance")]
    [InlineData("api/v1/accounts/%ZZ/balance")]
    [InlineData("api/v1/accounts/ACCOUNT-1/post")]
    [InlineData("api/v1/transactions/TX-1/status/extra")]
    public async Task UnsafeReadRouteMakesNoProviderOrCatalogCalls(string path)
    {
        var calls = 0;
        using var client = new HttpClient(new ProviderHandler(_ =>
        {
            calls++;
            return Task.FromResult(new HttpResponseMessage(HttpStatusCode.OK));
        }));
        var factory = new Mock<IHttpClientFactory>(MockBehavior.Strict);
        factory.Setup(instance => instance.CreateClient(nameof(ConnectorObApiGatewayService))).Returns(client);
        var catalog = new Mock<IConnectorInstitutionalCatalog>(MockBehavior.Strict);
        var service = new ConnectorObApiGatewayService(factory.Object,
            ConfigurationWith(("CoreBanking:TEST_CONNECTOR:UpstreamGatewayUrl", "https://provider.example.invalid")),
            NullLogger<ConnectorObApiGatewayService>.Instance, catalog.Object);

        var result = await service.ProxyGetAsync("TEST_CONNECTOR", path);

        result.StatusCode.Should().Be(HttpStatusCode.ServiceUnavailable);
        CoreBankingReadPayloadValidator.IsValid(path, "[]").Should().BeFalse();
        calls.Should().Be(0);
        factory.Verify(instance => instance.CreateClient(It.IsAny<string>()), Times.Never);
        catalog.VerifyNoOtherCalls();
    }

    [Theory]
    [InlineData("http://provider.example.invalid")]
    [InlineData("https://user:password@provider.example.invalid")]
    [InlineData("https://provider.example.invalid?override=true")]
    [InlineData("https://provider.example.invalid#fragment")]
    [InlineData("https://provider.example.invalid/base/../other")]
    [InlineData("https://provider.example.invalid/%2e%2e/")]
    [InlineData("https://provider.example.invalid\\other")]
    [InlineData("provider.example.invalid")]
    public async Task UnsafeUpstreamBaseMakesNoProviderCalls(string upstreamBase)
    {
        var calls = 0;
        using var client = new HttpClient(new ProviderHandler(_ =>
        {
            calls++;
            return Task.FromResult(new HttpResponseMessage(HttpStatusCode.OK));
        }));

        var result = await WithProvider(client, upstreamBase).ProxyGetAsync("TEST_CONNECTOR", "health");

        result.StatusCode.Should().Be(HttpStatusCode.ServiceUnavailable);
        calls.Should().Be(0);
    }

    private sealed class RequestProviderHandler(Func<HttpRequestMessage, HttpResponseMessage> respond) : HttpMessageHandler
    {
        protected override Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken cancellationToken) =>
            Task.FromResult(respond(request));
    }

    [Fact]
    public async Task ApprovedRelativeReadStaysUnderHttpsBasePath()
    {
        using var client = new HttpClient(new RequestProviderHandler(request =>
        {
            request.Method.Should().Be(HttpMethod.Get);
            request.RequestUri.Should().Be(new Uri("https://provider.example.invalid:8443/ob/api/v1/accounts/ACCOUNT-1/transactions?maxResults=1"));
            return new HttpResponseMessage(HttpStatusCode.OK) { Content = new StringContent("[]") };
        }));

        var result = await WithProvider(client, "https://provider.example.invalid:8443/ob")
            .ProxyGetAsync("TEST_CONNECTOR", "api/v1/accounts/ACCOUNT-1/transactions?maxResults=1");

        result.StatusCode.Should().Be(HttpStatusCode.OK);
    }

    [Fact]
    public async Task ChangedResponseDestinationCannotBecomeEvidence()
    {
        using var redirectedRequest = new HttpRequestMessage(HttpMethod.Get, "https://other.example.invalid/health");
        using var client = new HttpClient(new ProviderHandler(_ => Task.FromResult(new HttpResponseMessage(HttpStatusCode.OK)
        {
            RequestMessage = redirectedRequest,
            Content = new StringContent("{\"status\":\"healthy\"}")
        })));

        var result = await WithProvider(client).ProxyGetAsync("TEST_CONNECTOR", "health");

        result.StatusCode.Should().Be(HttpStatusCode.ServiceUnavailable);
    }

    private sealed class ChunkedProviderStream(byte[] bytes) : MemoryStream(bytes)
    {
        public override bool CanSeek => false;
        public int BytesRead { get; private set; }

        public override async ValueTask<int> ReadAsync(Memory<byte> buffer, CancellationToken cancellationToken = default)
        {
            var count = await base.ReadAsync(buffer[..Math.Min(buffer.Length, 4096)], cancellationToken);
            BytesRead += count;
            return count;
        }
    }

    [Theory]
    [InlineData(false, 1048576, true)]
    [InlineData(false, 1048577, false)]
    [InlineData(true, 1048576, true)]
    [InlineData(true, 1048577, false)]
    public async Task ProviderBodyLimitIncludesUnknownLengthStreams(bool chunked, int size, bool valid)
    {
        const string payload = "{\"status\":\"healthy\"}";
        var body = payload.PadRight(size);
        using var stream = new ChunkedProviderStream(System.Text.Encoding.UTF8.GetBytes(body));
        using HttpContent content = chunked ? new StreamContent(stream) : new StringContent(body);
        if (chunked) content.Headers.ContentLength.Should().BeNull();
        using var client = new HttpClient(new ProviderHandler(_ =>
        {
            var response = new HttpResponseMessage(HttpStatusCode.OK) { Content = content };
            if (chunked) response.Headers.TransferEncodingChunked = true;
            return Task.FromResult(response);
        }));

        var result = await WithProvider(client).ProxyGetAsync("TEST_CONNECTOR", "health");

        CoreBankingReadPayloadValidator.IsValid("health", body).Should().Be(valid);
        result.StatusCode.Should().Be(valid ? HttpStatusCode.OK : HttpStatusCode.ServiceUnavailable);
        stream.BytesRead.Should().BeLessThanOrEqualTo(1048577);
        if (valid) result.Body.Should().Be(body);
    }

    [Fact]
    public async Task DeclaredOversizedBodyIsRejectedBeforeReadingStream()
    {
        using var stream = new ChunkedProviderStream(System.Text.Encoding.UTF8.GetBytes("{\"status\":\"healthy\"}"));
        using var content = new StreamContent(stream);
        content.Headers.ContentLength = 1048577;
        using var client = new HttpClient(new ProviderHandler(_ => Task.FromResult(new HttpResponseMessage(HttpStatusCode.OK)
        {
            Content = content
        })));

        var result = await WithProvider(client).ProxyGetAsync("TEST_CONNECTOR", "health");

        result.StatusCode.Should().Be(HttpStatusCode.ServiceUnavailable);
        stream.BytesRead.Should().Be(0);
    }

    private sealed class NonCooperativeProviderStream : MemoryStream
    {
        public TaskCompletionSource<bool> Started { get; } = new(TaskCreationOptions.RunContinuationsAsynchronously);
        public TaskCompletionSource<int> Pending { get; } = new(TaskCreationOptions.RunContinuationsAsynchronously);
        public override bool CanSeek => false;

        public override ValueTask<int> ReadAsync(Memory<byte> buffer, CancellationToken cancellationToken = default)
        {
            Started.TrySetResult(true);
            return new ValueTask<int>(Pending.Task);
        }
    }

    [Fact]
    public async Task CallerCancellationStopsWaitingForNonCooperativeBodyStream()
    {
        using var cancellation = new CancellationTokenSource();
        using var stream = new NonCooperativeProviderStream();
        using var client = new HttpClient(new ProviderHandler(_ => Task.FromResult(new HttpResponseMessage(HttpStatusCode.OK)
        {
            Content = new StreamContent(stream)
        })));
        var read = WithProvider(client).ProxyGetAsync("TEST_CONNECTOR", "health", cancellation.Token);
        try
        {
            await stream.Started.Task.WaitAsync(TimeSpan.FromSeconds(2));
            cancellation.Cancel();
            var act = async () => await read.WaitAsync(TimeSpan.FromSeconds(2));
            await act.Should().ThrowAsync<OperationCanceledException>();
        }
        finally
        {
            cancellation.Cancel();
            stream.Pending.TrySetCanceled();
        }
    }

    [Fact]
    public async Task ProviderBodyLimitCountsUtf8BytesRatherThanCharacters()
    {
        var body = "{\"status\":\"healthy\",\"metadata\":\"" + new string('\u00e9', 524288) + "\"}";
        body.Length.Should().BeLessThan(1048576);
        CoreBankingReadPayloadValidator.IsValid("health", body).Should().BeFalse();
        using var client = new HttpClient(new ProviderHandler(_ => Task.FromResult(new HttpResponseMessage(HttpStatusCode.OK)
        {
            Content = new StringContent(body, System.Text.Encoding.UTF8, "application/json")
        })));

        var result = await WithProvider(client).ProxyGetAsync("TEST_CONNECTOR", "health");

        result.StatusCode.Should().Be(HttpStatusCode.ServiceUnavailable);
    }

    [Theory]
    [InlineData(10000, true)]
    [InlineData(10001, false)]
    public async Task ProviderArrayRecordLimitAppliesRecursively(int count, bool valid)
    {
        const string account = "{\"accountId\":\"A\",\"accountNumber\":\"N\",\"accountType\":\"C\",\"currency\":\"USD\",\"status\":\"A\"}";
        var body = "[" + string.Join(",", Enumerable.Repeat(account, count)) + "]";
        const string path = "api/v1/accounts/discover";
        CoreBankingReadPayloadValidator.IsValid(path, body).Should().Be(valid);
        var nested = "{\"status\":\"healthy\",\"metadata\":[" + string.Join(",", Enumerable.Repeat("0", count)) + "]}";
        CoreBankingReadPayloadValidator.IsValid("health", nested).Should().Be(valid);
        using var client = new HttpClient(new ProviderHandler(_ => Task.FromResult(new HttpResponseMessage(HttpStatusCode.OK)
        {
            Content = new StringContent(body)
        })));

        var result = await WithProvider(client).ProxyGetAsync("TEST_CONNECTOR", path);

        result.StatusCode.Should().Be(valid ? HttpStatusCode.OK : HttpStatusCode.ServiceUnavailable);
    }

    [Fact]
    public async Task CallerCancellationWinsWhenProviderReturnsSuccessIgnoringToken()
    {
        using var cancellation = new CancellationTokenSource();
        using var client = new HttpClient(new ProviderHandler(_ =>
        {
            cancellation.Cancel();
            return Task.FromResult(new HttpResponseMessage(HttpStatusCode.OK)
            {
                Content = new StringContent("{\"status\":\"healthy\"}")
            });
        }));

        var act = () => WithProvider(client).ProxyGetAsync("TEST_CONNECTOR", "health", cancellation.Token);

        await act.Should().ThrowAsync<OperationCanceledException>();
    }

    [Fact]
    public async Task CallerCancellationStopsWaitingForNonCooperativeProvider()
    {
        using var cancellation = new CancellationTokenSource();
        var pending = new TaskCompletionSource<HttpResponseMessage>(TaskCreationOptions.RunContinuationsAsynchronously);
        using var client = new HttpClient(new ProviderHandler(_ => pending.Task));
        var read = WithProvider(client).ProxyGetAsync("TEST_CONNECTOR", "health", cancellation.Token);
        cancellation.Cancel();
        try
        {
            var act = async () => await read.WaitAsync(TimeSpan.FromSeconds(2));
            await act.Should().ThrowAsync<OperationCanceledException>();
        }
        finally
        {
            pending.TrySetCanceled();
        }
    }

    [Fact]
    public async Task CallerCancellationWinsWhenCatalogIgnoresToken()
    {
        using var cancellation = new CancellationTokenSource();
        var catalog = new Mock<IConnectorInstitutionalCatalog>(MockBehavior.Strict);
        catalog.Setup(instance => instance.GetLedgerStateAsync("TEST_CONNECTOR", "ACCOUNT-1", null, It.IsAny<CancellationToken>()))
            .Returns(() =>
            {
                cancellation.Cancel();
                return Task.FromResult<LedgerStateResult?>(new LedgerStateResult(false, "ACCOUNT-1", 0, 0, null, null,
                    "USD", new DateTime(2026, 9, 12), new DateTime(2026, 9, 12)));
            });
        var service = new ConnectorObApiGatewayService(Mock.Of<IHttpClientFactory>(), ConfigurationWith(),
            NullLogger<ConnectorObApiGatewayService>.Instance, catalog.Object);

        var act = () => service.ProxyGetAsync("TEST_CONNECTOR", "api/v1/accounts/ACCOUNT-1/balance", cancellation.Token);

        await act.Should().ThrowAsync<OperationCanceledException>();
    }

    [Fact]
    public async Task ProviderExceptionDetailsNeverReachLogsOrResponse()
    {
        const string privateDetail = "private-provider-token-and-account";
        using var client = new HttpClient(new ProviderHandler(_ => throw new HttpRequestException(privateDetail)));
        var factory = new Mock<IHttpClientFactory>();
        factory.Setup(instance => instance.CreateClient(nameof(ConnectorObApiGatewayService))).Returns(client);
        var logger = new Mock<Microsoft.Extensions.Logging.ILogger<ConnectorObApiGatewayService>>();
        var service = new ConnectorObApiGatewayService(factory.Object,
            ConfigurationWith(("CoreBanking:TEST_CONNECTOR:UpstreamGatewayUrl", "https://provider.example.invalid")), logger.Object);

        var result = await service.ProxyGetAsync("TEST_CONNECTOR", "health");

        result.StatusCode.Should().Be(HttpStatusCode.ServiceUnavailable);
        result.Body.Should().NotContain(privateDetail);
        logger.Invocations.Should().NotBeEmpty();
        foreach (var invocation in logger.Invocations.Where(invocation => invocation.Method.Name == "Log"))
        {
            invocation.Arguments[2].ToString().Should().NotContain(privateDetail).And.NotContain("provider.example.invalid");
            invocation.Arguments[3].Should().BeNull();
        }
    }

    private const string TcsBancsGatewayKey = "CoreBanking:TCSBaNCS:GatewayUrl";

    private static IConfiguration ConfigurationWith(params (string Key, string Value)[] settings)
        => new ConfigurationBuilder()
            .AddInMemoryCollection(settings.Select(s => new KeyValuePair<string, string?>(s.Key, s.Value)))
            .Build();

    private static ServiceProvider BuildProvider(IConfiguration configuration)
    {
        var services = new ServiceCollection();
        services.AddLogging();
        services.AddSingleton(configuration);
        services.AddSingleton(Mock.Of<IAuditTrail>());
        services.AddSingleton(Mock.Of<ILickSigner>());
        services.AddCoreBankingConnectors(configuration);
        return services.BuildServiceProvider();
    }

    private static HttpClientHandler GetPrimaryHandler(ServiceProvider provider, string clientName)
    {
        var handler = provider.GetRequiredService<IHttpMessageHandlerFactory>().CreateHandler(clientName);
        while (handler is DelegatingHandler delegatingHandler)
        {
            handler = Assert.IsAssignableFrom<HttpMessageHandler>(delegatingHandler.InnerHandler);
        }

        return Assert.IsType<HttpClientHandler>(handler);
    }

    [Fact]
    public void GatewayNamedClient_DisablesAutomaticRedirectsAndCookies()
    {
        using var provider = BuildProvider(ConfigurationWith());

        var handler = GetPrimaryHandler(provider, nameof(ConnectorObApiGatewayService));

        handler.AllowAutoRedirect.Should().BeFalse();
        handler.UseCookies.Should().BeFalse();
    }

    [Theory]
    [InlineData("Avaloq", typeof(AvaloqConnector))]
    [InlineData("Backbase", typeof(BackbaseConnector))]
    [InlineData("Bantotal", typeof(BantotalConnector))]
    [InlineData("FIS", typeof(FISConnector))]
    [InlineData("Finacle", typeof(FinacleConnector))]
    [InlineData("Finastra", typeof(FinastraConnector))]
    [InlineData("Fiserv", typeof(FiservConnector))]
    [InlineData("Flexcube", typeof(FlexcubeConnector))]
    [InlineData("Hogan", typeof(HoganConnector))]
    [InlineData("Mambu", typeof(MambuConnector))]
    [InlineData("Nucleus", typeof(NucleusConnector))]
    [InlineData("OFSS", typeof(OFSSConnector))]
    [InlineData("SAPBanking", typeof(SAPBankingConnector))]
    [InlineData("Silverlake", typeof(SilverlakeConnector))]
    [InlineData("TCSBaNCS", typeof(TCSBaNCSConnector))]
    [InlineData("Temenos", typeof(TemenosConnector))]
    public void ConfiguredTypedClient_DisablesAutomaticRedirectsAndCookies(string connectorName, Type connectorType)
    {
        var configuration = ConfigurationWith(
            ($"CoreBanking:{connectorName}:GatewayUrl", "https://provider.example.invalid"));
        using var provider = BuildProvider(configuration);

        provider.GetRequiredService<IServiceProviderIsService>().IsService(connectorType).Should().BeTrue();
        var handler = GetPrimaryHandler(provider, connectorType.Name);

        handler.AllowAutoRedirect.Should().BeFalse();
        handler.UseCookies.Should().BeFalse();
    }

    [Fact]
    public void NoConfiguredGateways_ResolvesEmptyRatherThanThrowing()
    {
        using var provider = BuildProvider(ConfigurationWith());

        var connectors = provider.GetServices<ICoreBankingConnector>();

        connectors.Should().BeEmpty();
    }

    [Fact]
    public void ConfiguredGateway_MakesThatConnectorResolvable()
    {
        var configuration = ConfigurationWith((AvaloqGatewayKey, "https://avaloq.example.invalid"));

        using var provider = BuildProvider(configuration);
        var connectors = provider.GetServices<ICoreBankingConnector>().ToList();

        connectors.Should().ContainSingle();
        connectors[0].ConnectorId.Should().Be("AVALOQ_CBS");
    }

    [Fact]
    public void PreviouslyUnwiredConnectorsBecomeReachableWhenConfigured()
    {
        // TCS BaNCS ships a full implementation but was never registered, so the
        // registry reported a healthy estate while silently omitting it.
        var configuration = ConfigurationWith((TcsBancsGatewayKey, "https://bancs.example.invalid"));

        using var provider = BuildProvider(configuration);
        var connectors = provider.GetServices<ICoreBankingConnector>().ToList();

        connectors.Select(c => c.ConnectorId).Should().Contain("TCS_BANCS");
    }

    [Fact]
    public void OnlyConfiguredConnectorsAreRegistered()
    {
        var configuration = ConfigurationWith(
            (AvaloqGatewayKey, "https://avaloq.example.invalid"),
            (TcsBancsGatewayKey, "https://bancs.example.invalid"));

        using var provider = BuildProvider(configuration);
        var ids = provider.GetServices<ICoreBankingConnector>().Select(c => c.ConnectorId).ToList();

        ids.Should().BeEquivalentTo(new[] { "AVALOQ_CBS", "TCS_BANCS" });
    }

    [Fact]
    public void GetConfiguredConnectorSettings_ReportsOnlyConfiguredKeys()
    {
        var configuration = ConfigurationWith((AvaloqGatewayKey, "https://avaloq.example.invalid"));

        var configured = CoreBanking.Connectors.Module.DependencyInjection
            .GetConfiguredConnectorSettings(configuration);

        configured.Should().BeEquivalentTo(new[] { AvaloqGatewayKey });
    }

    [Fact]
    public void AllSixteenConnectorsAreEligibleForRegistration()
    {
        var everyGateway = new[]
        {
            "Avaloq", "Backbase", "Bantotal", "FIS", "Finacle", "Finastra", "Fiserv", "Flexcube",
            "Hogan", "Mambu", "Nucleus", "OFSS", "SAPBanking", "Silverlake", "TCSBaNCS", "Temenos",
        }.Select(name => ($"CoreBanking:{name}:GatewayUrl", $"https://{name}.example.invalid")).ToArray();

        using var provider = BuildProvider(ConfigurationWith(everyGateway));

        provider.GetServices<ICoreBankingConnector>().Should().HaveCount(16);
    }
}
