using System.Net;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;
using RTGSConnector.Module.Iso20022;
using RTGSConnector.Module.Models;
using RTGSConnector.Module.Services;
using Xunit;

namespace RTGSConnector.Module.Tests;

public sealed class Pacs002AcknowledgementTests
{
    private const string Uetr = "ab581b09-f2f7-4897-b0e3-8e1294a7f41d";
    private static string Document(string content, string? uetr = null) =>
        "<Document xmlns=\"urn:iso:std:iso:20022:tech:xsd:pacs.002.001.10\"><FIToFIPmtStsRpt>"
        + content.Replace("<TxInfAndSts>", $"<TxInfAndSts><OrgnlUETR>{uetr ?? Uetr}</OrgnlUETR>")
        + "</FIToFIPmtStsRpt></Document>";

    [Theory]
    [InlineData("ACSP")]
    [InlineData("ACSC")]
    [InlineData("RJCT")]
    public void PreservesExplicitStatusAndServicerReference(string status)
    {
        var result = Pacs002Acknowledgement.Parse(Document(
            $"<TxInfAndSts><TxSts>{status}</TxSts><OrgnlTxId>request-id</OrgnlTxId><AcctSvcrRef>bank-ref</AcctSvcrRef></TxInfAndSts>"), Uetr);
        Assert.Equal(status, result.Status);
        Assert.Equal("bank-ref", result.BankReference);
    }

    [Theory]
    [InlineData("<TxInfAndSts><TxSts>ACSP</TxSts><OrgnlTxId>request-id</OrgnlTxId></TxInfAndSts>")]
    [InlineData("<TxInfAndSts><TxSts>UNRECOGNIZED</TxSts><AcctSvcrRef>bank-ref</AcctSvcrRef></TxInfAndSts>")]
    [InlineData("<TxInfAndSts><AcctSvcrRef>bank-ref</AcctSvcrRef></TxInfAndSts>")]
    [InlineData("<TxInfAndSts><TxSts>ACSP</TxSts><AcctSvcrRef> </AcctSvcrRef></TxInfAndSts>")]
    [InlineData("<TxInfAndSts><TxSts>ACSP</TxSts><TxSts>RJCT</TxSts><AcctSvcrRef>bank-ref</AcctSvcrRef></TxInfAndSts>")]
    [InlineData("<TxInfAndSts/><TxInfAndSts/>")]
    [InlineData("<GrpHdr><GrpSts>ACSC</GrpSts></GrpHdr>")]
    public void RejectsMissingOrAmbiguousEvidence(string content)
    {
        var exception = Assert.Throws<InvalidOperationException>(() => Pacs002Acknowledgement.Parse(Document(content), Uetr));
        Assert.Contains("UNKNOWN", exception.Message);
    }

    [Fact]
    public void RejectsWrongDocumentType()
    {
        Assert.Throws<InvalidOperationException>(() => Pacs002Acknowledgement.Parse("<Document><FIToFIPmtStsRpt/></Document>", Uetr));
    }

    [Fact]
    public void RejectsUnrelatedTransaction()
    {
        var body = Document("<TxInfAndSts><TxSts>ACSC</TxSts><AcctSvcrRef>bank-ref</AcctSvcrRef></TxInfAndSts>");
        Assert.Throws<InvalidOperationException>(() => Pacs002Acknowledgement.Parse(body, Guid.Empty.ToString()));
    }

    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public async Task MalformedAcknowledgementNeverPromotesOrPolls(bool pasa)
    {
        // Unique UETR per test: the process-wide duplicate-execution guard would
        // otherwise deny a second settlement attempt for the same payment identity.
        var uetr = Guid.NewGuid().ToString();
        using var transport = new ResponseHandler();
        using var http = new HttpClient(transport);
        var factory = new ClientFactory(http);
        var ledger = new TestLedger();
        var events = new TestEvents();
        var configuration = new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string, string?>
        {
            ["LICK:HMAC_KEY"] = "offline-only-test-signing-key",
            ["SARB_RTGS_ENDPOINT"] = "https://switch.invalid/rtgs",
            ["PASA_SUBMIT_ENDPOINT"] = "https://switch.invalid/pasa"
        }).Build();
        var signer = new LickSigner(configuration);
        if (pasa)
        {
            var client = new PasaSettlementClient(factory, signer, ledger, events, configuration,
                NullLogger<PasaSettlementClient>.Instance);
            await Assert.ThrowsAsync<InvalidOperationException>(() => client.SettleAsync(new PasaSettlementRequest(
                uetr, "Test Sender", "TESTZAJJ", "test-source", "Test Receiver", "TESTZAJJ",
                "test-destination", "000000", 1m, "ZAR", "test-node")));
        }
        else
        {
            var client = new SarbRtgsClient(factory, signer, ledger, events, configuration,
                NullLogger<SarbRtgsClient>.Instance);
            await Assert.ThrowsAsync<InvalidOperationException>(() => client.SubmitAsync(new SarbRtgsRequest(
                uetr, "Test Sender", "TESTZAJJ", "test-source", "Test Receiver", "TESTZAJJ",
                "test-destination", "000000", 1m, "ZAR", PaymentPurpose.OTHR)));
        }
        Assert.Equal(1, transport.Calls);
        Assert.Equal(new[] { ApoState.UNKNOWN }, ledger.Updates);
        Assert.Contains(events.Topics, topic => topic == "korenet-settlement-errors");
    }

    [Theory]
    [InlineData(true)]
    [InlineData(false)]
    public async Task PasaCrossingNeverProvesBeneficiaryCreditOrAvailability(bool crossed)
    {
        var uetr = Guid.NewGuid().ToString();
        using var transport = new CrossingResponseHandler(uetr);
        using var http = new HttpClient(transport);
        var ledger = new TestLedger();
        var events = new TestEvents();
        var configuration = new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string, string?>
        {
            ["LICK:HMAC_KEY"] = "offline-only-test-signing-key",
            ["PASA_SUBMIT_ENDPOINT"] = "https://switch.invalid/pasa",
            ["PASA_NODEDESK_ENDPOINT"] = "https://switch.invalid/nodedesk",
            ["PASA_NODEDESK_TIMEOUT_SEC"] = crossed ? "10" : "0"
        }).Build();
        var client = new PasaSettlementClient(new ClientFactory(http), new LickSigner(configuration),
            ledger, events, configuration, NullLogger<PasaSettlementClient>.Instance);

        var result = await client.SettleAsync(new PasaSettlementRequest(
            uetr, "Test Sender", "TESTZAJJ", "test-source", "Test Receiver", "TESTZAJJ",
            "test-destination", "000000", 1m, "ZAR", "test-node"));

        Assert.Equal(crossed, result.NodeDeskCrossed);
        Assert.Equal(ApoState.DEPENDABLE, result.State);
        Assert.All(ledger.Updates, state => Assert.Equal(ApoState.DEPENDABLE, state));
        Assert.Contains("beneficiary-account credit and availability unverified", result.RejectReason);
        Assert.Contains("do not redispatch", result.RejectReason);
        Assert.Equal(crossed ? 2 : 1, transport.Calls);
    }

    [Theory]
    [InlineData(true)]
    [InlineData(false)]
    public async Task UncertainTransportRemainsUnknown(bool pasa)
    {
        var uetr = Guid.NewGuid().ToString();
        using var transport = new AmbiguousTransportHandler();
        using var http = new HttpClient(transport);
        var ledger = new TestLedger();
        var configuration = new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string, string?>
        {
            ["LICK:HMAC_KEY"] = "offline-only-test-signing-key",
            ["PASA_SUBMIT_ENDPOINT"] = "https://switch.invalid/pasa",
            ["SARB_RTGS_ENDPOINT"] = "https://switch.invalid/rtgs"
        }).Build();
        var factory = new ClientFactory(http);
        var signer = new LickSigner(configuration);
        var events = new TestEvents();
        if (pasa)
        {
            var client = new PasaSettlementClient(factory, signer, ledger, events, configuration,
                NullLogger<PasaSettlementClient>.Instance);
            var ex = await Assert.ThrowsAsync<InvalidOperationException>(() => client.SettleAsync(
                new PasaSettlementRequest(uetr, "Sender", "TESTZAJJ", "test-source", "Receiver",
                    "TESTZAJJ", "test-destination", "000000", 1m, "ZAR", "test-node")));
            Assert.Contains("do not redispatch", ex.Message);
        }
        else
        {
            var client = new SarbRtgsClient(factory, signer, ledger, events, configuration,
                NullLogger<SarbRtgsClient>.Instance);
            var ex = await Assert.ThrowsAsync<InvalidOperationException>(() => client.SubmitAsync(
                new SarbRtgsRequest(uetr, "Sender", "TESTZAJJ", "test-source", "Receiver",
                    "TESTZAJJ", "test-destination", "000000", 1m, "ZAR", PaymentPurpose.OTHR)));
            Assert.Contains("do not redispatch", ex.Message);
        }
        Assert.Equal(new[] { ApoState.UNKNOWN }, ledger.Updates);
        Assert.Equal(1, transport.Calls);
    }

    private sealed class AmbiguousTransportHandler : HttpMessageHandler
    {
        public int Calls { get; private set; }
        protected override Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken cancellationToken)
        {
            Calls++;
            throw new HttpRequestException("Synthetic transport interruption");
        }
    }

    private sealed class CrossingResponseHandler(string uetr) : HttpMessageHandler
    {
        public int Calls { get; private set; }
        protected override Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken cancellationToken)
        {
            Calls++;
            var body = request.Method == HttpMethod.Post
                ? Document("<TxInfAndSts><TxSts>ACSC</TxSts><AcctSvcrRef>offline-bank-ref</AcctSvcrRef></TxInfAndSts>", uetr)
                : "{\"crossed\":true}";
            return Task.FromResult(new HttpResponseMessage(HttpStatusCode.OK) { Content = new StringContent(body) });
        }
    }

    private sealed class ResponseHandler : HttpMessageHandler
    {
        public int Calls { get; private set; }
        protected override Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken cancellationToken)
        {
            Calls++;
            return Task.FromResult(new HttpResponseMessage(HttpStatusCode.OK) { Content = new StringContent("<invalid/>") });
        }
    }

    private sealed class ClientFactory(HttpClient client) : IHttpClientFactory
    {
        public HttpClient CreateClient(string name) => client;
    }

    private sealed class TestEvents : IEventPublisher
    {
        public List<string> Topics { get; } = [];
        public Task PublishAsync(string topic, string subject, object payload, IDictionary<string, string>? props = null)
        {
            Topics.Add(topic);
            return Task.CompletedTask;
        }
    }

    private sealed class TestLedger : IRtgsLedger
    {
        public List<ApoState> Updates { get; } = [];
        public Task<bool> PingAsync() => Task.FromResult(true);
        public Task UpsertAsync(SettlementRecord record) => Task.CompletedTask;
        public Task<SettlementRecord?> GetAsync(string uetr) => Task.FromResult<SettlementRecord?>(null);
        public Task<IReadOnlyList<SettlementRecord>> ListAsync(SettlementRail rail, int limit = 100)
            => Task.FromResult<IReadOnlyList<SettlementRecord>>([]);
        public Task UpdateStateAsync(string uetr, ApoState newState, string? railReference = null)
        {
            Updates.Add(newState);
            return Task.CompletedTask;
        }
    }
}
