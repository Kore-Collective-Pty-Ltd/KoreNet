using KoreNet.API.Models;
using KoreNet.API.Services;
using KoreNet.API.Controllers;
using KoreNet.API.Services.StandardBank;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using System.Net;
using System.Text;
using System.Text.Json;
using Xunit;

namespace KoreNet.API.Tests;

public class StandardBankIso20022AckStoreTests
{
    [Fact]
    public void IsComplete_accepts_acsc_settlement_for_intra_bank_h2h()
    {
        var store = new StandardBankIso20022AckStore();
        store.RegisterInitiation("11111111-1111-4111-8111-111111111111", "RB-TEST", "SB-PAY-1");
        store.UpsertAck(new StandardBankIso20022InboundAckRequest
        {
            Uetr = "11111111-1111-4111-8111-111111111111",
            MessageType = "pain.002.001.10",
            GroupStatus = "ACCP",
            Source = "TEST",
        });
        store.UpsertAck(new StandardBankIso20022InboundAckRequest
        {
            Uetr = "11111111-1111-4111-8111-111111111111",
            MessageType = "pacs.002.001.10",
            GroupStatus = "ACSC",
            Source = "TEST",
        });

        Assert.True(store.TryGet("11111111-1111-4111-8111-111111111111", out var state));
        Assert.NotNull(state);
        Assert.True(state!.IsComplete);
    }

    [Fact]
    public void IsRejected_detects_rjct_on_pain002()
    {
        var store = new StandardBankIso20022AckStore();
        store.UpsertAck(new StandardBankIso20022InboundAckRequest
        {
            Uetr = "22222222-2222-4222-8222-222222222222",
            MessageType = "pain.002.001.10",
            GroupStatus = "RJCT",
            Source = "TEST",
        });

        Assert.True(store.TryGet("22222222-2222-4222-8222-222222222222", out var state));
        Assert.NotNull(state);
        Assert.True(state!.IsRejected);
    }
}

public class StandardBankH2HControllerPortalTests
{
    private const string CanonicalPortal = "https://standardbank.korenet.cloud";

    [Fact]
    public void Integration_pack_advertises_working_canonical_portal()
    {
        var controller = CreateController();

        var result = Assert.IsType<OkObjectResult>(controller.GetIntegrationPack());
        using var document = JsonDocument.Parse(JsonSerializer.Serialize(result.Value));

        Assert.Equal(CanonicalPortal, document.RootElement.GetProperty("portal").GetString());
    }

    [Fact]
    public async Task Credential_status_advertises_working_same_origin_upload_page()
    {
        var controller = CreateController();

        var result = Assert.IsType<OkObjectResult>(await controller.CredentialsStatus(CancellationToken.None));
        using var document = JsonDocument.Parse(JsonSerializer.Serialize(result.Value));

        Assert.Equal(
            $"{CanonicalPortal}/h2h-credentials",
            document.RootElement.GetProperty("portalUi").GetString());
        Assert.Equal(
            "/api/v1/standardbank/h2h/credentials",
            document.RootElement.GetProperty("uploadEndpoint").GetString());
    }

    private static StandardBankH2HController CreateController()
    {
        var credentials = new Mock<IStandardBankPortalCredentialsService>();
        credentials
            .Setup(service => service.GetStatusAsync(It.IsAny<CancellationToken>()))
            .ReturnsAsync(new StandardBankPortalCredentialStatus());

        return new StandardBankH2HController(
            new ConfigurationBuilder().Build(),
            Mock.Of<IStandardBankH2HOmegaUltraOrchestrator>(),
            credentials.Object);
    }
}

public class StandardBankIso20022OrchestrationServiceTests
{
    [Fact]
    public async Task DispatchLiquidityBatchAsync_rejects_missing_source_account()
    {
        var service = new StandardBankIso20022OrchestrationService(
            Mock.Of<IStandardBankApiService>(),
            new StandardBankIso20022AckStore(),
            Mock.Of<IISO20022OrchestratorService>(),
            NullLogger<StandardBankIso20022OrchestrationService>.Instance);

        var result = await service.DispatchLiquidityBatchAsync(new StandardBankH2HLiquidityBatchRequest
        {
            RunbookId = "RB-TEST",
            CorrelationId = "corr-1",
            Transfers =
            [
                new StandardBankH2HLiquidityTransferLeg
                {
                    Sequence = 1,
                    BeneficiaryName = "TEST",
                    AccountNumber = "1234567890",
                    Amount = "100.00",
                    ValueDate = "2026-06-03",
                }
            ],
        });

        Assert.False(result.Success);
        Assert.Equal("sourceAccount is required", result.Error);
    }
}

public class StandardBankH2HEndpointResolverTests
{
    private static IConfiguration Config(params (string Key, string Value)[] values) =>
        new ConfigurationBuilder()
            .AddInMemoryCollection(values.Select(value =>
                new KeyValuePair<string, string?>(value.Key, value.Value)))
            .Build();

    [Fact]
    public void H2HBaseUrl_does_not_fall_back_to_production_or_korenet_edge()
    {
        var configuration = Config(
            ("StandardBankApi:BaseUrl", "https://production.example"),
            ("StandardBankApi:EdgeBaseUrl", "https://standardbank.edge.korenet.cloud"));

        var error = Assert.Throws<InvalidOperationException>(() =>
            StandardBankApiCredentialResolver.ResolveBaseUrl(configuration, StandardBankRail.H2H));

        Assert.Contains("STANDARD-BANK-H2H-API-BASE-URL", error.Message);
    }

    [Fact]
    public void H2HAuthUrl_does_not_fall_back_to_production_auth_url()
    {
        var configuration = Config(
            ("StandardBankApi:AuthUrl", "https://production-auth.example/oauth2/token"));

        var error = Assert.Throws<InvalidOperationException>(() =>
            StandardBankApiCredentialResolver.ResolveAuthUrl(configuration, StandardBankRail.H2H));

        Assert.Contains("STANDARD-BANK-H2H-AUTH-URL", error.Message);
    }

    [Theory]
    [InlineData("STANDARD-BANK-H2H-API-BASE-URL", "http://h2h.example")]
    [InlineData("STANDARD-BANK-H2H-AUTH-URL", "not-a-url")]
    public void H2HEndpoints_require_absolute_https(string key, string value)
    {
        var configuration = Config((key, value));

        Assert.Throws<InvalidOperationException>(() => key.Contains("AUTH", StringComparison.Ordinal)
            ? StandardBankApiCredentialResolver.ResolveAuthUrl(configuration, StandardBankRail.H2H)
            : StandardBankApiCredentialResolver.ResolveBaseUrl(configuration, StandardBankRail.H2H));
    }

    [Fact]
    public void H2HEndpoints_resolve_bank_supplied_https_values()
    {
        var configuration = Config(
            ("STANDARD-BANK-H2H-API-BASE-URL", "https://h2h.example/payments/"),
            ("STANDARD-BANK-H2H-AUTH-URL", "https://auth.example/oauth2/token"));

        Assert.Equal(
            "https://h2h.example/payments/",
            StandardBankApiCredentialResolver.ResolveBaseUrl(configuration, StandardBankRail.H2H));
        Assert.Equal(
            "https://auth.example/oauth2/token",
            StandardBankApiCredentialResolver.ResolveAuthUrl(configuration, StandardBankRail.H2H));
    }
}

public class StandardBankApiServiceTests
{
    private static IConfiguration ReadyConfig(bool armed = true) =>
        new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string, string?>
        {
            ["StandardBankApi:BaseUrl"] = "https://production.example/",
            ["StandardBankApi:UseSovereignStack"] = "false",
            ["STANDARD-BANK-H2H-CLIENT-ID"] = "h2h-client",
            ["STANDARD-BANK-H2H-CLIENT-SECRET"] = "h2h-secret",
            ["STANDARD-BANK-H2H-API-KEY"] = "h2h-api-key",
            ["STANDARD-BANK-H2H-API-BASE-URL"] = "https://h2h.example/api/",
            ["STANDARD-BANK-H2H-AUTH-URL"] = "https://auth.example/oauth2/token",
            ["STANDARD-BANK-H2H-ARMED"] = armed ? "true" : "false",
            ["StandardBankApi:TrustedTopology"] = "true",
            ["KORENET_AP_NUMBER"] = "TEST-ASN-SB",
            ["StandardBankApi:TrustedTopologyReference"] = "SB-TRUST-REF-TEST",
        }).Build();

    [Fact]
    public async Task SubmitH2H_uses_h2h_hosts_credentials_and_topology_headers()
    {
        var handler = new RecordingHandler(
            Json(HttpStatusCode.OK, "{\"access_token\":\"token\"}"),
            Json(HttpStatusCode.OK, "{\"paymentId\":\"SB-REAL-1\",\"status\":\"SUBMITTED\"}"));
        var service = new StandardBankApiService(
            new HttpClient(handler),
            ReadyConfig(),
            NullLogger<StandardBankApiService>.Instance);

        var result = await service.SubmitH2HPain001Async(Request());

        Assert.True(result.Success);
        Assert.Equal("SB-REAL-1", result.StandardBankPaymentId);
        Assert.Equal("https://auth.example/oauth2/token", handler.Requests[0].Uri);
        Assert.StartsWith("https://h2h.example/api/host-to-host/iso20022/pain001", handler.Requests[1].Uri);
        Assert.Equal("h2h-api-key", handler.Requests[0].Headers["x-api-key"]);
        Assert.Equal("h2h-api-key", handler.Requests[1].Headers["x-api-key"]);
        Assert.Equal("TEST-ASN-SB", handler.Requests[0].Headers["X-KoreNet-ASN"]);
        Assert.Equal("SB-TRUST-REF-TEST", handler.Requests[1].Headers["X-KoreNet-Topology-Trust-Ref"]);
    }

    [Fact]
    public async Task SubmitH2H_rejects_2xx_without_bank_payment_id()
    {
        var handler = new RecordingHandler(
            Json(HttpStatusCode.OK, "{\"access_token\":\"token\"}"),
            Json(HttpStatusCode.OK, "{\"status\":\"SUBMITTED\"}"));
        var service = new StandardBankApiService(
            new HttpClient(handler),
            ReadyConfig(),
            NullLogger<StandardBankApiService>.Instance);

        var result = await service.SubmitH2HPain001Async(Request());

        Assert.False(result.Success);
        Assert.Null(result.StandardBankPaymentId);
        Assert.Contains("UNKNOWN", result.Error);
    }

    [Fact]
    public async Task SubmitH2H_disarmed_rail_sends_no_http_requests()
    {
        var handler = new RecordingHandler();
        var service = new StandardBankApiService(
            new HttpClient(handler),
            ReadyConfig(armed: false),
            NullLogger<StandardBankApiService>.Instance);

        var result = await service.SubmitH2HPain001Async(Request());

        Assert.False(result.Success);
        Assert.Contains("DISARMED", result.Error);
        Assert.Empty(handler.Requests);
    }

    private static StandardBankIso20022InitiationRequest Request() => new()
    {
        Pain001Xml = "<Document />",
        Uetr = "11111111-1111-4111-8111-111111111111",
        RunbookId = "RB-TEST",
        IdempotencyKey = "idem-1",
        Amount = 1000m,
    };

    private static HttpResponseMessage Json(HttpStatusCode status, string body) => new(status)
    {
        Content = new StringContent(body, Encoding.UTF8, "application/json")
    };

    private sealed class RecordingHandler(params HttpResponseMessage[] responses) : HttpMessageHandler
    {
        private readonly Queue<HttpResponseMessage> _responses = new(responses);

        public List<RecordedRequest> Requests { get; } = [];

        protected override Task<HttpResponseMessage> SendAsync(
            HttpRequestMessage request,
            CancellationToken cancellationToken)
        {
            Requests.Add(new RecordedRequest(
                request.RequestUri!.ToString(),
                request.Headers.ToDictionary(
                    header => header.Key,
                    header => string.Join(",", header.Value),
                    StringComparer.OrdinalIgnoreCase)));

            if (_responses.Count == 0)
            {
                throw new InvalidOperationException("Unexpected HTTP request");
            }

            return Task.FromResult(_responses.Dequeue());
        }
    }

    private sealed record RecordedRequest(string Uri, Dictionary<string, string> Headers);
}
