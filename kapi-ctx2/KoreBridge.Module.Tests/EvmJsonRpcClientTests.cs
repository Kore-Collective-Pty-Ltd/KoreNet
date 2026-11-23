using System;
using System.Collections.Generic;
using System.Net;
using System.Net.Http;
using System.Threading;
using System.Threading.Tasks;
using FluentAssertions;
using KoreBridge.Module.Services;
using Xunit;

namespace KoreBridge.Module.Tests;

/// <summary>
/// Unit tests for <see cref="EvmJsonRpcClient"/> — the PR-9 real JSON-RPC
/// client that replaces the fabricated <c>return true;</c> / hard-coded
/// <c>(1_000_000, 50, SYNCED)</c> stubs in
/// <c>CrossChainOrchestrationService.MonitorChainAsync</c>.
///
/// Uses a programmable <see cref="FakeHandler"/> so no network calls are
/// made; each test asserts a pure request/response contract.
/// </summary>
public sealed class EvmJsonRpcClientTests
{
    private const string Rpc = "https://example-rpc/";

    [Fact]
    public async Task GetBlockNumber_parses_hex_result()
    {
        var handler = new FakeHandler(_ => Json("{\"jsonrpc\":\"2.0\",\"id\":1,\"result\":\"0x1a2b\"}"));
        var client = MakeClient(handler);

        var height = await client.GetBlockNumberAsync(Rpc);

        height.Should().Be(0x1a2b);
        handler.LastRequestBody.Should().Contain("\"method\":\"eth_blockNumber\"");
    }

    [Fact]
    public async Task GetTransactionReceipt_success_parses_fields()
    {
        const string tx = "0xabcdef0011223344556677889900aabbccddeeff00112233445566778899aabb";
        var payload =
            "{\"jsonrpc\":\"2.0\",\"id\":1,\"result\":{" +
            "\"transactionHash\":\"" + tx + "\"," +
            "\"blockNumber\":\"0x10\"," +
            "\"status\":\"0x1\"," +
            "\"gasUsed\":\"0x5208\"," +
            "\"from\":\"0x1111111111111111111111111111111111111111\"," +
            "\"to\":\"0x2222222222222222222222222222222222222222\"}}";
        var handler = new FakeHandler(_ => Json(payload));
        var client = MakeClient(handler);

        var r = await client.GetTransactionReceiptAsync(Rpc, tx);

        r.Should().NotBeNull();
        r!.TransactionHash.Should().Be(tx);
        r.BlockNumber.Should().Be(0x10);
        r.Status.Should().BeTrue();
        r.GasUsed.Should().Be(0x5208);
    }

    [Fact]
    public async Task GetTransactionReceipt_reverted_status_is_false()
    {
        var tx = "0x" + new string('a', 64);
        var payload =
            "{\"jsonrpc\":\"2.0\",\"id\":1,\"result\":{" +
            "\"transactionHash\":\"" + tx + "\"," +
            "\"blockNumber\":\"0x1\",\"status\":\"0x0\",\"gasUsed\":\"0x1\"}}";
        var client = MakeClient(new FakeHandler(_ => Json(payload)));

        var r = await client.GetTransactionReceiptAsync(Rpc, tx);

        r!.Status.Should().BeFalse();
    }

    [Fact]
    public async Task GetTransactionReceipt_null_result_returns_null()
    {
        var client = MakeClient(new FakeHandler(_ => Json("{\"jsonrpc\":\"2.0\",\"id\":1,\"result\":null}")));
        var r = await client.GetTransactionReceiptAsync(Rpc, "0x" + new string('1', 64));
        r.Should().BeNull();
    }

    [Fact]
    public async Task GetSyncStatus_false_means_not_syncing()
    {
        var client = MakeClient(new FakeHandler(_ => Json("{\"jsonrpc\":\"2.0\",\"id\":1,\"result\":false}")));
        var s = await client.GetSyncStatusAsync(Rpc);
        s.Syncing.Should().BeFalse();
    }

    [Fact]
    public async Task GetSyncStatus_object_parses_current_and_highest()
    {
        const string payload = "{\"jsonrpc\":\"2.0\",\"id\":1,\"result\":{\"currentBlock\":\"0x5\",\"highestBlock\":\"0xa\"}}";
        var client = MakeClient(new FakeHandler(_ => Json(payload)));

        var s = await client.GetSyncStatusAsync(Rpc);

        s.Syncing.Should().BeTrue();
        s.CurrentBlock.Should().Be(5);
        s.HighestBlock.Should().Be(10);
    }

    [Fact]
    public async Task GetPeerCount_parses_hex()
    {
        var client = MakeClient(new FakeHandler(_ => Json("{\"jsonrpc\":\"2.0\",\"id\":1,\"result\":\"0x20\"}")));
        var peers = await client.GetPeerCountAsync(Rpc);
        peers.Should().Be(0x20);
    }

    [Fact]
    public async Task Rpc_error_payload_throws()
    {
        const string payload = "{\"jsonrpc\":\"2.0\",\"id\":1,\"error\":{\"code\":-32000,\"message\":\"stale\"}}";
        var client = MakeClient(new FakeHandler(_ => Json(payload)));
        Func<Task> act = () => client.GetBlockNumberAsync(Rpc);
        await act.Should().ThrowAsync<EvmJsonRpcException>().WithMessage("*stale*");
    }

    [Fact]
    public async Task Non_2xx_status_throws()
    {
        var client = MakeClient(new FakeHandler(_ => new HttpResponseMessage(HttpStatusCode.InternalServerError)
        {
            Content = new StringContent("kaboom"),
        }));
        Func<Task> act = () => client.GetBlockNumberAsync(Rpc);
        await act.Should().ThrowAsync<EvmJsonRpcException>().WithMessage("*500*");
    }

    [Fact]
    public async Task Missing_result_field_throws()
    {
        var client = MakeClient(new FakeHandler(_ => Json("{\"jsonrpc\":\"2.0\",\"id\":1}")));
        Func<Task> act = () => client.GetBlockNumberAsync(Rpc);
        await act.Should().ThrowAsync<EvmJsonRpcException>().WithMessage("*missing 'result'*");
    }

    [Fact]
    public async Task Malformed_json_throws()
    {
        var client = MakeClient(new FakeHandler(_ => Json("not-json")));
        Func<Task> act = () => client.GetBlockNumberAsync(Rpc);
        await act.Should().ThrowAsync<EvmJsonRpcException>().WithMessage("*malformed JSON*");
    }

    [Fact]
    public async Task Empty_rpc_url_throws_fail_closed()
    {
        var client = MakeClient(new FakeHandler(_ => Json("{}")));
        Func<Task> act = () => client.GetBlockNumberAsync("");
        await act.Should().ThrowAsync<EvmJsonRpcException>().WithMessage("*fail-closed*");
    }

    // ──────────────────────────────────────────────────────────
    // Helpers

    private static HttpResponseMessage Json(string body) =>
        new(HttpStatusCode.OK) { Content = new StringContent(body, System.Text.Encoding.UTF8, "application/json") };

    private static EvmJsonRpcClient MakeClient(FakeHandler handler)
    {
        var factory = new StubHttpClientFactory(handler);
        return new EvmJsonRpcClient(factory);
    }

    private sealed class FakeHandler : HttpMessageHandler
    {
        private readonly Func<HttpRequestMessage, HttpResponseMessage> _fn;
        public string? LastRequestBody { get; private set; }

        public FakeHandler(Func<HttpRequestMessage, HttpResponseMessage> fn) => _fn = fn;

        protected override async Task<HttpResponseMessage> SendAsync(
            HttpRequestMessage request,
            CancellationToken cancellationToken)
        {
            if (request.Content is not null)
                LastRequestBody = await request.Content.ReadAsStringAsync(cancellationToken);
            return _fn(request);
        }
    }

    private sealed class StubHttpClientFactory : IHttpClientFactory
    {
        private readonly HttpMessageHandler _handler;
        public StubHttpClientFactory(HttpMessageHandler h) => _handler = h;
        public HttpClient CreateClient(string name) => new(_handler, disposeHandler: false);
    }
}
