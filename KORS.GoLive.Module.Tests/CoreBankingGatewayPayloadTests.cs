using Common.Fabric.Audit;
using Common.Fabric.Security;
using CoreBanking.Connectors.Module.Abstractions;
using CoreBanking.Connectors.Module.Connectors;
using FluentAssertions;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using System.IO;
using System.Net;
using System.Text.Json;
using System.Text.Json.Nodes;
using Xunit;

namespace KORS.GoLive.Module.Tests;

public class CoreBankingGatewayPayloadTests
{
    private const string AccountId = "ACCOUNT+1";
    private const string TransactionId = "TX+1";
    private const string NostroId = "NOSTRO+1";
    private const string InvalidEvidence = "Invalid core-banking read evidence.";
    private static readonly DateTime EvidenceDate = new(2026, 9, 12, 0, 0, 0, DateTimeKind.Utc);
    private static readonly string[] Vendors =
    {
        "Avaloq", "Backbase", "Bantotal", "FIS", "Finacle", "Finastra", "Fiserv", "Flexcube",
        "Hogan", "Mambu", "Nucleus", "OFSS", "SAPBanking", "Silverlake", "TCSBaNCS", "Temenos"
    };
    private static readonly string[] Reads = { "discovery", "balance", "transactions", "status", "artifacts", "nostro" };
    private static readonly HashSet<string> LimitOnlyVendors = new()
    {
        "Avaloq", "Backbase", "Bantotal", "Finastra", "Nucleus", "OFSS", "Silverlake", "TCSBaNCS"
    };

    public static IEnumerable<object[]> HealthCases()
    {
        foreach (var vendor in Vendors)
        foreach (var body in new[]
        {
            "<html>private-provider-detail</html>", "null", "{}", "[]",
            "{\"status\":\"unhealthy\"}", "{\"isHealthy\":false}",
            "{\"status\":\"healthy\",\"success\":false}", "{\"status\":\"healthy\"}"
        })
            yield return new object[] { vendor, body, body == "{\"status\":\"healthy\"}" };
    }

    public static IEnumerable<object[]> InvalidReadCases()
    {
        foreach (var vendor in Vendors)
        foreach (var read in Reads)
        {
            foreach (var scenario in new[] { "html", "null", "empty-object", "incomplete" })
                yield return new object[] { vendor, read, scenario };
            if (read is "discovery" or "transactions" or "artifacts")
                yield return new object[] { vendor, read, "null-item" };
            if (read != "discovery")
                yield return new object[] { vendor, read, "wrong-id" };
        }
    }

    public static IEnumerable<object[]> ValidReadCases()
    {
        foreach (var vendor in Vendors)
        foreach (var read in Reads)
        {
            yield return new object[] { vendor, read, "complete" };
            if (read is "discovery" or "transactions" or "artifacts")
                yield return new object[] { vendor, read, "empty-array" };
            else
                yield return new object[] { vendor, read, "explicit-failure" };
        }
    }

    public static IEnumerable<object[]> HttpFailureCases()
    {
        foreach (var vendor in Vendors)
        foreach (var read in Reads.Append("health"))
            yield return new object[] { vendor, read };
    }

    [Theory]
    [MemberData(nameof(HealthCases))]
    public async Task HealthRequiresHealthyJsonAndDisposesResources(string vendor, string body, bool expectedHealthy)
    {
        using var handler = new ProviderHandler(body);
        using var client = new HttpClient(handler);
        var result = await CreateConnector(vendor, client).CheckHealthAsync();

        result.IsHealthy.Should().Be(expectedHealthy);
        if (!expectedHealthy)
            result.ErrorMessage.Should().NotContain("private-provider-detail");
        AssertRequestAndDisposal(handler, vendor, "health");
    }

    [Theory]
    [MemberData(nameof(InvalidReadCases))]
    public async Task InvalidEvidenceCannotBecomeSuccessfulRead(string vendor, string read, string scenario)
    {
        using var handler = new ProviderHandler(Payload(read, scenario));
        using var client = new HttpClient(handler);
        var connector = CreateConnector(vendor, client);

        if (scenario == "null" && read is "discovery" or "transactions" or "artifacts")
        {
            (await ReadAsync(connector, read)).Should().BeFalse();
        }
        else
        {
            Func<Task> action = async () => { await ReadAsync(connector, read); };
            await action.Should().ThrowExactlyAsync<InvalidDataException>().WithMessage(InvalidEvidence);
        }

        AssertRequestAndDisposal(handler, vendor, read);
    }

    [Theory]
    [MemberData(nameof(ValidReadCases))]
    public async Task ValidEvidencePreservesNegativeAmountsEmptyArraysAndFailureFlags(string vendor, string read, string scenario)
    {
        using var handler = new ProviderHandler(Payload(read, scenario));
        using var client = new HttpClient(handler);

        var success = await ReadAsync(CreateConnector(vendor, client), read, scenario == "complete");

        success.Should().Be(scenario != "explicit-failure");
        AssertRequestAndDisposal(handler, vendor, read);
    }

    [Theory]
    [MemberData(nameof(HttpFailureCases))]
    public async Task UnsuccessfulHttpReadDisposesResourcesWithoutSuccess(string vendor, string read)
    {
        using var handler = new ProviderHandler("{\"status\":\"healthy\"}", HttpStatusCode.BadGateway);
        using var client = new HttpClient(handler);
        var connector = CreateConnector(vendor, client);

        if (read == "health")
            (await connector.CheckHealthAsync()).IsHealthy.Should().BeFalse();
        else if (LimitOnlyVendors.Contains(vendor) && read is "discovery" or "balance" or "transactions" or "status")
        {
            Func<Task> action = async () => { await ReadAsync(connector, read); };
            await action.Should().ThrowAsync<HttpRequestException>();
        }
        else
            (await ReadAsync(connector, read)).Should().BeFalse();

        AssertRequestAndDisposal(handler, vendor, read);
    }

    private static string Payload(string read, string scenario)
    {
        if (scenario == "html") return "<html>private-provider-detail</html>";
        if (scenario == "null") return " \r\nnull\t";
        if (scenario == "empty-object") return "{}";
        if (scenario == "empty-array") return "[]";
        if (scenario == "null-item") return "[null]";

        object evidence = read switch
        {
            "discovery" => new[] { new DiscoveredAccount(AccountId, "TEST-ACCOUNT", "CURRENT", "USD",
                null, null, null, null, -12.3400m, -56.7800m, EvidenceDate, "ACTIVE") },
            "balance" => new LedgerStateResult(true, AccountId, -56.7800m, -12.3400m, null, null,
                "USD", EvidenceDate, EvidenceDate),
            "transactions" => new[] { new CoreBankingTransaction(TransactionId, AccountId, "DEBIT", -12.3400m,
                "USD", EvidenceDate, EvidenceDate, null, null, null, null, null, null, PostingStates.POSTED, null) },
            "status" => new PostingStatusResult(true, TransactionId, PostingStates.POSTED, EvidenceDate,
                EvidenceDate, -12.3400m, "USD", null),
            "artifacts" => new[] { new BankingArtifact("ARTIFACT-1", ArtifactTypes.CREDIT_ADVICE,
                TransactionId, "application/pdf", new byte[] { 1, 2, 3 }, null, EvidenceDate) },
            "nostro" => new NostroQueryResult(true, NostroId, -56.7800m, -12.3400m, null, null,
                "USD", EvidenceDate, new List<NostroMovement>()),
            _ => throw new ArgumentOutOfRangeException(nameof(read))
        };
        var root = JsonSerializer.SerializeToNode(evidence)!;
        var record = (root is JsonArray records ? records[0] : root)!.AsObject();
        if (scenario == "explicit-failure") record["Success"] = false;
        if (scenario == "wrong-id")
            record[read switch
            {
                "status" or "artifacts" => "TransactionId",
                "nostro" => "NostroAccountId",
                _ => "AccountId"
            }] = "UNRELATED-ID";
        if (scenario == "incomplete")
            record.Remove(read switch
            {
                "discovery" => "AccountNumber",
                "balance" => "BookBalance",
                "transactions" => "Amount",
                "status" => "PostingState",
                "artifacts" => "RetrievedAt",
                "nostro" => "ClosingBalance",
                _ => throw new ArgumentOutOfRangeException(nameof(read))
            });
        return root.ToJsonString();
    }

    private static async Task<bool> ReadAsync(ICoreBankingConnector connector, string read, bool assertValues = false)
    {
        switch (read)
        {
            case "discovery":
                var discovery = await connector.DiscoverAccountsAsync(new AccountDiscoveryRequest("TEST-INSTITUTION"));
                if (assertValues) discovery.Accounts.Should().ContainSingle().Which.AvailableBalance.Should().Be(-12.3400m);
                return discovery.Success;
            case "balance":
                var balance = await connector.QueryLedgerStateAsync(new LedgerStateRequest(AccountId, "USD", EvidenceDate));
                if (assertValues)
                {
                    balance.AccountId.Should().Be(AccountId);
                    balance.BookBalance.Should().Be(-56.7800m);
                    balance.AvailableBalance.Should().Be(-12.3400m);
                }
                return balance.Success;
            case "transactions":
                var transactions = await connector.RetrieveTransactionsAsync(new TransactionRetrievalRequest(AccountId,
                    EvidenceDate.AddDays(-1), EvidenceDate));
                if (assertValues) transactions.Transactions.Should().ContainSingle().Which.Amount.Should().Be(-12.3400m);
                return transactions.Success;
            case "status":
                var status = await connector.QueryPostingStatusAsync(new PostingStatusRequest(TransactionId, Uetr: "test+uetr"));
                if (assertValues)
                {
                    status.TransactionId.Should().Be(TransactionId);
                    status.PostedAmount.Should().Be(-12.3400m);
                }
                return status.Success;
            case "artifacts":
                var artifacts = await connector.RetrieveArtifactsAsync(new ArtifactRetrievalRequest(TransactionId, ArtifactTypes.CREDIT_ADVICE));
                if (assertValues) artifacts.Artifacts.Should().ContainSingle().Which.Content.Should().Equal(new byte[] { 1, 2, 3 });
                return artifacts.Success;
            case "nostro":
                var nostro = await connector.QueryNostroAsync(new NostroQueryRequest(NostroId, EvidenceDate, "USD"));
                if (assertValues)
                {
                    nostro.NostroAccountId.Should().Be(NostroId);
                    nostro.OpeningBalance.Should().Be(-56.7800m);
                    nostro.ClosingBalance.Should().Be(-12.3400m);
                }
                return nostro.Success;
            default:
                throw new ArgumentOutOfRangeException(nameof(read));
        }
    }

    private static void AssertRequestAndDisposal(ProviderHandler handler, string vendor, string read)
    {
        var limitOnly = LimitOnlyVendors.Contains(vendor);
        var route = read switch
        {
            "health" => "/health",
            "discovery" => "/api/v1/accounts/discover?institutionId=TEST-INSTITUTION" + (limitOnly ? "" : "&maxResults=1000"),
            "balance" => "/api/v1/accounts/ACCOUNT%2B1/balance?asOfDate=2026-09-12",
            "transactions" => "/api/v1/accounts/ACCOUNT%2B1/transactions" + (limitOnly
                ? "?from=2026-09-11&to=2026-09-12&limit=5000"
                : "?fromDate=2026-09-11&toDate=2026-09-12&maxResults=5000"),
            "status" => "/api/v1/transactions/TX%2B1/status" + (limitOnly ? "" : "?uetr=test%2Buetr"),
            "artifacts" => "/api/v1/transactions/TX%2B1/artifacts?type=CREDIT_ADVICE",
            "nostro" => "/api/v1/nostro/NOSTRO%2B1?asOfDate=2026-09-12",
            _ => throw new ArgumentOutOfRangeException(nameof(read))
        };
        handler.Requests.Should().ContainSingle().Which.PathAndQuery.Should().Be("/gateway/vendor" + route);
        handler.ResponseContent.Disposed.Should().BeTrue();
        handler.RequestContent.Disposed.Should().BeTrue();
    }

    private sealed class TrackedContent(string body) : StringContent(body)
    {
        public bool Disposed { get; private set; }
        protected override void Dispose(bool disposing)
        {
            if (disposing) Disposed = true;
            base.Dispose(disposing);
        }
    }

    private sealed class ProviderHandler(string body, HttpStatusCode statusCode = HttpStatusCode.OK) : HttpMessageHandler
    {
        public List<Uri> Requests { get; } = new();
        public TrackedContent ResponseContent { get; } = new(body);
        public TrackedContent RequestContent { get; } = new("");

        protected override Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken cancellationToken)
        {
            request.Method.Should().Be(HttpMethod.Get);
            request.RequestUri.Should().NotBeNull();
            Requests.Add(request.RequestUri!);
            request.Content = RequestContent;
            return Task.FromResult(new HttpResponseMessage(statusCode) { Content = ResponseContent });
        }
    }

    private static ICoreBankingConnector CreateConnector(string vendor, HttpClient client)
    {
        var config = new ConfigurationBuilder().AddInMemoryCollection(new[]
        {
            new KeyValuePair<string, string?>($"CoreBanking:{vendor}:GatewayUrl", "https://provider.example.invalid/gateway/vendor")
        }).Build();
        var audit = Mock.Of<IAuditTrail>();
        var signer = Mock.Of<ILickSigner>();

        return vendor switch
        {
            "Avaloq" => new AvaloqConnector(NullLogger<AvaloqConnector>.Instance, audit, signer, client, config),
            "Backbase" => new BackbaseConnector(NullLogger<BackbaseConnector>.Instance, audit, signer, client, config),
            "Bantotal" => new BantotalConnector(NullLogger<BantotalConnector>.Instance, audit, signer, client, config),
            "FIS" => new FISConnector(NullLogger<FISConnector>.Instance, audit, signer, client, config),
            "Finacle" => new FinacleConnector(NullLogger<FinacleConnector>.Instance, audit, signer, client, config),
            "Finastra" => new FinastraConnector(NullLogger<FinastraConnector>.Instance, audit, signer, client, config),
            "Fiserv" => new FiservConnector(NullLogger<FiservConnector>.Instance, audit, signer, client, config),
            "Flexcube" => new FlexcubeConnector(NullLogger<FlexcubeConnector>.Instance, audit, signer, client, config),
            "Hogan" => new HoganConnector(NullLogger<HoganConnector>.Instance, audit, signer, client, config),
            "Mambu" => new MambuConnector(NullLogger<MambuConnector>.Instance, audit, signer, client, config),
            "Nucleus" => new NucleusConnector(NullLogger<NucleusConnector>.Instance, audit, signer, client, config),
            "OFSS" => new OFSSConnector(NullLogger<OFSSConnector>.Instance, audit, signer, client, config),
            "SAPBanking" => new SAPBankingConnector(NullLogger<SAPBankingConnector>.Instance, audit, signer, client, config),
            "Silverlake" => new SilverlakeConnector(NullLogger<SilverlakeConnector>.Instance, audit, signer, client, config),
            "TCSBaNCS" => new TCSBaNCSConnector(NullLogger<TCSBaNCSConnector>.Instance, audit, signer, client, config),
            "Temenos" => new TemenosConnector(NullLogger<TemenosConnector>.Instance, audit, signer, client, config),
            _ => throw new ArgumentOutOfRangeException(nameof(vendor), vendor, "Unknown connector implementation.")
        };
    }
}