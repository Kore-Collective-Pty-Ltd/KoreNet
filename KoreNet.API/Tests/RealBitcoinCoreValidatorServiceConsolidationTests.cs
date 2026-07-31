using System.Net;
using System.Text;
using System.Text.Json;
using KoreNet.API.Services;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace KoreNet.API.Tests;

public sealed class RealBitcoinCoreValidatorServiceConsolidationTests
{
    private const string ChangeAddress = "bc1qownedchangeaddress000000000000000000000";
    private const string RawTransaction = "020000000001";
    private const string ValidTxId = "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa";

    [Fact]
    public async Task Disabled_MakesZeroRpcCalls()
    {
        var handler = new RpcHandler();
        var service = CreateService(handler, enabled: "TRUE");

        var result = await service.ConsolidateUtxosAsync(2);

        Assert.False(result.Success);
        Assert.Contains("governance-disabled", result.Error, StringComparison.Ordinal);
        Assert.Empty(handler.Requests);
    }

    [Theory]
    [InlineData(1)]
    [InlineData(11)]
    public async Task InvalidMinimum_MakesZeroRpcCalls(int minimum)
    {
        var handler = new RpcHandler();
        var service = CreateService(handler, maximumInputs: 10);

        var result = await service.ConsolidateUtxosAsync(minimum);

        Assert.False(result.Success);
        Assert.Contains("between 2", result.Error, StringComparison.Ordinal);
        Assert.Empty(handler.Requests);
    }

    [Fact]
    public async Task InsufficientEligibleUtxos_IsTruthfulNoOpAndNeverSignsOrBroadcasts()
    {
        var handler = new RpcHandler(
            SyncedResponse(),
            RpcResult("[{\"txid\":\"a\",\"vout\":0,\"amount\":0.001,\"confirmations\":6,\"spendable\":true,\"solvable\":true,\"safe\":true}]"));
        var service = CreateService(handler);

        var result = await service.ConsolidateUtxosAsync(2);

        Assert.True(result.Success);
        Assert.Equal(0, result.ConsolidatedUtxoCount);
        Assert.Equal(0d, result.TotalAmountConsolidated);
        Assert.Empty(result.ConsolidationTxHash);
        Assert.Empty(result.Error);
        Assert.Equal(new[] { "getblockchaininfo", "listunspent" }, handler.Methods);
    }

    [Fact]
    public async Task UnsafeUnspendableAndUnsolvableUtxos_AreFiltered()
    {
        var handler = new RpcHandler(
            SyncedResponse(),
            RpcResult("[" +
                "{\"txid\":\"safe\",\"vout\":0,\"amount\":0.001,\"confirmations\":6,\"spendable\":true,\"solvable\":true,\"safe\":true}," +
                "{\"txid\":\"unsafe\",\"vout\":0,\"amount\":0.001,\"confirmations\":6,\"spendable\":true,\"solvable\":true,\"safe\":false}," +
                "{\"txid\":\"locked\",\"vout\":0,\"amount\":0.001,\"confirmations\":6,\"spendable\":false,\"solvable\":true,\"safe\":true}," +
                "{\"txid\":\"watchonly\",\"vout\":0,\"amount\":0.001,\"confirmations\":6,\"spendable\":true,\"solvable\":false,\"safe\":true}]"));
        var service = CreateService(handler);

        var result = await service.ConsolidateUtxosAsync(2);

        Assert.True(result.Success);
        Assert.Equal(0, result.ConsolidatedUtxoCount);
        Assert.Equal(new[] { "getblockchaininfo", "listunspent" }, handler.Methods);
        var listParameters = handler.Requests[1].Parameters;
        Assert.Equal(1, listParameters[0].GetInt32());
        Assert.False(listParameters[3].GetBoolean());
    }

    [Fact]
    public async Task HappyPath_UsesOrderedPsbtRpcFlowAndMapsRealResult()
    {
        var handler = CreateHappyPathHandler(ValidTxId);
        var service = CreateService(handler);

        var result = await service.ConsolidateUtxosAsync(2);

        Assert.True(result.Success);
        Assert.Equal(2, result.ConsolidatedUtxoCount);
        Assert.Equal(0.003d, result.TotalAmountConsolidated, 8);
        Assert.Equal(ValidTxId, result.ConsolidationTxHash);
        Assert.Equal(0.00000136d, result.EstimatedFeeSaved, 12);
        Assert.Equal(
            new[]
            {
                "getblockchaininfo", "listunspent", "getnewaddress", "walletcreatefundedpsbt",
                "walletprocesspsbt", "finalizepsbt", "decoderawtransaction", "testmempoolaccept", "sendrawtransaction"
            },
            handler.Methods);

        var fundParameters = handler.Requests[3].Parameters;
        Assert.Equal("small", fundParameters[0][0].GetProperty("txid").GetString());
        Assert.Equal(1, fundParameters[0][0].GetProperty("vout").GetInt32());
        Assert.Equal("large", fundParameters[0][1].GetProperty("txid").GetString());
        Assert.Equal(0, fundParameters[0][1].GetProperty("vout").GetInt32());
        Assert.Equal(ChangeAddress, fundParameters[1][0].EnumerateObject().Single().Name);
        Assert.False(fundParameters[3].GetProperty("add_inputs").GetBoolean());
        Assert.Equal(0, fundParameters[3].GetProperty("subtractFeeFromOutputs")[0].GetInt32());
        Assert.False(fundParameters[3].GetProperty("lockUnspents").GetBoolean());
        Assert.True(fundParameters[3].GetProperty("replaceable").GetBoolean());
        Assert.Equal(2m, fundParameters[3].GetProperty("fee_rate").GetDecimal());
        Assert.Equal("http://bitcoin.test:8332/wallet/consolidation-wallet", handler.Requests[3].Uri.AbsoluteUri);
    }

    [Fact]
    public async Task IncompleteSigning_FailsBeforeBroadcast()
    {
        var handler = new RpcHandler(
            SyncedResponse(), EligibleResponse(), RpcString(ChangeAddress), FundedResponse(),
            RpcResult("{\"complete\":false,\"psbt\":\"processed\"}"));
        var service = CreateService(handler);

        var result = await service.ConsolidateUtxosAsync(2);

        Assert.False(result.Success);
        Assert.Contains("could not completely sign", result.Error, StringComparison.Ordinal);
        Assert.DoesNotContain("sendrawtransaction", handler.Methods);
        Assert.Equal("walletprocesspsbt", handler.Methods[^1]);
    }

    [Fact]
    public async Task MempoolRejection_FailsBeforeBroadcastAndSurfacesReason()
    {
        var handler = CreateHappyPathHandler(ValidTxId, mempoolAllowed: false);
        var service = CreateService(handler);

        var result = await service.ConsolidateUtxosAsync(2);

        Assert.False(result.Success);
        Assert.Contains("txn-mempool-conflict", result.Error, StringComparison.Ordinal);
        Assert.DoesNotContain("sendrawtransaction", handler.Methods);
        Assert.Equal("testmempoolaccept", handler.Methods[^1]);
    }

    [Fact]
    public async Task MalformedBroadcastTransactionId_IsRejected()
    {
        var handler = CreateHappyPathHandler("not-a-transaction-id");
        var service = CreateService(handler);

        var result = await service.ConsolidateUtxosAsync(2);

        Assert.False(result.Success);
        Assert.Empty(result.ConsolidationTxHash);
        Assert.Contains("malformed transaction id", result.Error, StringComparison.Ordinal);
        Assert.Equal("sendrawtransaction", handler.Methods[^1]);
    }

    private static RealBitcoinCoreValidatorService CreateService(
        RpcHandler handler,
        string enabled = "true",
        int maximumInputs = 100)
    {
        var values = new Dictionary<string, string?>
        {
            ["Bitcoin:RpcUrl"] = "http://bitcoin.test:8332",
            ["Bitcoin:RpcUser"] = "test-user",
            ["Bitcoin:RpcPassword"] = "test-password",
            ["Bitcoin:WalletName"] = "consolidation-wallet",
            ["Bitcoin:EnableUtxoConsolidation"] = enabled,
            ["Bitcoin:UtxoConsolidationMaxInputs"] = maximumInputs.ToString(),
            ["Bitcoin:UtxoConsolidationFeeRateSatPerVbyte"] = "2"
        };
        var configuration = new ConfigurationBuilder().AddInMemoryCollection(values).Build();
        return new RealBitcoinCoreValidatorService(
            NullLogger<RealBitcoinCoreValidatorService>.Instance,
            configuration,
            new FakeHttpClientFactory(handler));
    }

    private static RpcHandler CreateHappyPathHandler(string transactionId, bool mempoolAllowed = true)
    {
        return new RpcHandler(
            SyncedResponse(),
            EligibleResponse(),
            RpcString(ChangeAddress),
            FundedResponse(),
            RpcResult("{\"complete\":true,\"psbt\":\"processed\"}"),
            RpcResult($"{{\"complete\":true,\"hex\":\"{RawTransaction}\"}}"),
            RpcResult("{\"vin\":[{\"txid\":\"small\",\"vout\":1},{\"txid\":\"large\",\"vout\":0}]," +
                $"\"vout\":[{{\"value\":0.00299,\"scriptPubKey\":{{\"address\":\"{ChangeAddress}\"}}}}]}}"),
            RpcResult(mempoolAllowed
                ? "[{\"allowed\":true}]"
                : "[{\"allowed\":false,\"reject-reason\":\"txn-mempool-conflict\"}]"),
            RpcString(transactionId));
    }

    private static string SyncedResponse() => RpcResult("{\"initialblockdownload\":false,\"verificationprogress\":1.0}");

    private static string EligibleResponse() => RpcResult("[" +
        "{\"txid\":\"large\",\"vout\":0,\"amount\":0.002,\"confirmations\":6,\"spendable\":true,\"solvable\":true,\"safe\":true}," +
        "{\"txid\":\"small\",\"vout\":1,\"amount\":0.001,\"confirmations\":6,\"spendable\":true,\"solvable\":true,\"safe\":true}]");

    private static string FundedResponse() => RpcResult("{\"psbt\":\"funded\",\"fee\":0.00001}");

    private static string RpcString(string value) => RpcResult(JsonSerializer.Serialize(value));

    private static string RpcResult(string result) => $"{{\"result\":{result},\"error\":null,\"id\":\"test\"}}";

    private sealed class FakeHttpClientFactory(RpcHandler handler) : IHttpClientFactory
    {
        public HttpClient CreateClient(string name) => new(handler, disposeHandler: false);
    }

    private sealed class RpcHandler(params string[] responses) : HttpMessageHandler
    {
        private readonly Queue<string> _responses = new(responses);

        public List<RpcRequest> Requests { get; } = new();

        public IReadOnlyList<string> Methods => Requests.Select(request => request.Method).ToArray();

        protected override async Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken cancellationToken)
        {
            var body = await request.Content!.ReadAsStringAsync(cancellationToken);
            using var document = JsonDocument.Parse(body);
            Requests.Add(new RpcRequest(
                document.RootElement.GetProperty("method").GetString()!,
                document.RootElement.GetProperty("params").Clone(),
                request.RequestUri!));

            if (_responses.Count == 0)
            {
                throw new InvalidOperationException("Unexpected Bitcoin RPC call.");
            }

            return new HttpResponseMessage(HttpStatusCode.OK)
            {
                Content = new StringContent(_responses.Dequeue(), Encoding.UTF8, "application/json")
            };
        }
    }

    private sealed record RpcRequest(string Method, JsonElement Parameters, Uri Uri);
}