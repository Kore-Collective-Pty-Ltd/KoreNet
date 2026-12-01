using System.Net;
using KoreNet.API.Services.Gateway;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace KoreNet.API.Tests;

/// <summary>
/// W5-MCP-GATEWAY: kind allow-listing on the sovereign gateway POST path.
/// /api/v1/mcp/{server}/invoke must only reach kind:Mcp endpoints — a
/// ControlPlane/Mesh/Memory key must be denied 403 naming the kind restriction,
/// and unknown keys stay denied-by-default.
/// </summary>
public sealed class SovereignGatewayMcpKindGateTests
{
    private static SovereignGatewayService BuildService(
        Func<HttpRequestMessage, HttpResponseMessage>? respond = null)
    {
        var handler = new RecordingHandler(request => respond?.Invoke(request)
            ?? new HttpResponseMessage(HttpStatusCode.OK)
            {
                Content = new StringContent("{\"jsonrpc\":\"2.0\",\"id\":1,\"result\":{}}"),
            });
        return new SovereignGatewayService(
            new StubHttpClientFactory(new HttpClient(handler)),
            NullLogger<SovereignGatewayService>.Instance);
    }

    [Fact]
    public async Task PostAsync_McpKind_InvokeAllowed()
    {
        var service = BuildService();

        var result = await service.PostAsync(
            "korenet", string.Empty, "{\"jsonrpc\":\"2.0\",\"id\":1,\"method\":\"tools/list\"}",
            "corr-1", CancellationToken.None, SovereignSurfaceKind.Mcp);

        Assert.True(result.Ok);
        Assert.Equal(200, result.StatusCode);
        Assert.Null(result.Error);
    }

    [Fact]
    public async Task PostAsync_ControlPlaneKind_InvokeRejected403()
    {
        var service = BuildService();

        var result = await service.PostAsync(
            "pnr", string.Empty, "{\"jsonrpc\":\"2.0\",\"id\":1,\"method\":\"tools/list\"}",
            "corr-2", CancellationToken.None, SovereignSurfaceKind.Mcp);

        Assert.False(result.Ok);
        Assert.Equal(403, result.StatusCode);
        Assert.Contains("ControlPlane", result.Error);
        Assert.Contains("Mcp", result.Error);
    }

    [Fact]
    public async Task PostAsync_MeshKind_InvokeRejected403()
    {
        var service = BuildService();

        var result = await service.PostAsync(
            "fleet-topology", string.Empty, "{\"jsonrpc\":\"2.0\",\"id\":1,\"method\":\"tools/list\"}",
            "corr-3", CancellationToken.None, SovereignSurfaceKind.Mcp);

        Assert.False(result.Ok);
        Assert.Equal(403, result.StatusCode);
        Assert.Contains("Mesh", result.Error);
    }

    [Fact]
    public async Task PostAsync_MemoryKind_InvokeRejected403()
    {
        var service = BuildService();

        var result = await service.PostAsync(
            "vectormesh", string.Empty, "{\"jsonrpc\":\"2.0\",\"id\":1,\"method\":\"tools/list\"}",
            "corr-4", CancellationToken.None, SovereignSurfaceKind.Mcp);

        Assert.False(result.Ok);
        Assert.Equal(403, result.StatusCode);
        Assert.Contains("Memory", result.Error);
    }

    [Fact]
    public async Task PostAsync_UnknownServer_Rejected403()
    {
        var service = BuildService();

        var result = await service.PostAsync(
            "not-a-real-server", string.Empty, "{\"jsonrpc\":\"2.0\",\"id\":1,\"method\":\"tools/list\"}",
            "corr-5", CancellationToken.None, SovereignSurfaceKind.Mcp);

        Assert.False(result.Ok);
        Assert.Equal(403, result.StatusCode);
        Assert.Contains("allow-list", result.Error);
    }

    [Fact]
    public async Task PostAsync_NoRequiredKind_PreservesExistingBehavior()
    {
        // Ungated callers (if any) keep the pre-W5 contract: any allow-listed key
        // may be POSTed. The MCP surface always passes requiredKind=Mcp.
        var service = BuildService();

        var result = await service.PostAsync(
            "pnr", string.Empty, "{}", "corr-6", CancellationToken.None);

        Assert.True(result.Ok);
    }

    [Fact]
    public async Task PostAsync_MemorySurface_StillReachesVectormesh()
    {
        var service = BuildService();

        var result = await service.PostAsync(
            "vectormesh", "/api/memory/retrieve", "{\"query\":\"x\"}",
            "corr-7", CancellationToken.None, SovereignSurfaceKind.Memory);

        Assert.True(result.Ok);
        Assert.Equal(200, result.StatusCode);
    }

    private sealed class StubHttpClientFactory(HttpClient client) : IHttpClientFactory
    {
        public HttpClient CreateClient(string name) => client;
    }

    private sealed class RecordingHandler(
        Func<HttpRequestMessage, HttpResponseMessage> respond) : HttpMessageHandler
    {
        protected override Task<HttpResponseMessage> SendAsync(
            HttpRequestMessage request,
            CancellationToken cancellationToken) => Task.FromResult(respond(request));
    }
}
