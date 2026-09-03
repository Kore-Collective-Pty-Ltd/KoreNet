using System.Net;
using System.Text;
using Azure.Core;
using Microsoft.Extensions.Options;
using MicrosoftFabric.Integration.Module.Services;
using Xunit;

namespace MicrosoftFabric.Integration.Module.Tests;

public sealed class MicrosoftFabricApiClientTests
{
    private const string WorkspaceId = "f57e12c3-9665-42da-8de8-e3b19bf3dd35";
    private const string CapacityId = "b580ed50-b31f-4401-8ab6-a14510f65b4c";

    [Fact]
    public async Task ReadsWorkspaceCapacityAndItemsWithFabricBearerToken()
    {
        var handler = new RoutingHandler(request => request.RequestUri!.PathAndQuery switch
        {
            "/v1/workspaces/" + WorkspaceId => Json("""
                {"id":"f57e12c3-9665-42da-8de8-e3b19bf3dd35","displayName":"KoreNet","type":"Workspace",
                "capacityId":"b580ed50-b31f-4401-8ab6-a14510f65b4c","capacityRegion":"South Africa North",
                "capacityAssignmentProgress":"Completed"}
                """),
            "/v1/capacities/" + CapacityId => Json("""
                {"id":"b580ed50-b31f-4401-8ab6-a14510f65b4c","displayName":"korenetfabric01",
                "sku":"F2","region":"South Africa North","state":"Active"}
                """),
            "/v1/workspaces/" + WorkspaceId + "/items" => Json("""
                {"value":[{"id":"751692aa-538d-4d4d-83da-84c00e47f016","displayName":"KoreNetLakehouse",
                "type":"Lakehouse","workspaceId":"f57e12c3-9665-42da-8de8-e3b19bf3dd35"}]}
                """),
            _ => new HttpResponseMessage(HttpStatusCode.NotFound)
        });
        var client = CreateClient(handler);

        var workspace = await client.GetWorkspaceAsync();
        var capacity = await client.GetCapacityAsync();
        var items = await client.ListItemsAsync();

        Assert.Equal("KoreNet", workspace.DisplayName);
        Assert.Equal("Active", capacity.State);
        Assert.Single(items);
        Assert.All(handler.Requests, request =>
            Assert.Equal("Bearer fabric-token", request.Authorization));
    }

    [Fact]
    public async Task RejectsContinuationOutsideOfficialFabricHost()
    {
        var handler = new RoutingHandler(_ => Json("""
            {"value":[],"continuationUri":"https://attacker.example/v1/workspaces"}
            """));
        var client = CreateClient(handler);

        var error = await Assert.ThrowsAsync<InvalidOperationException>(
            () => client.ListItemsAsync());

        Assert.Contains("untrusted continuation URI", error.Message);
    }

    [Fact]
    public async Task ReadsOnlyTheConfiguredCapacity()
    {
        var handler = new RoutingHandler(request =>
            request.RequestUri!.PathAndQuery == "/v1/capacities/" + CapacityId
                ? Json("""
                    {"id":"b580ed50-b31f-4401-8ab6-a14510f65b4c","displayName":"korenetfabric01",
                    "sku":"F2","region":"South Africa North","state":"Active"}
                    """)
                : new HttpResponseMessage(HttpStatusCode.NotFound));
        var client = CreateClient(handler);

        var capacity = await client.GetCapacityAsync();

        Assert.Equal(CapacityId, capacity.Id);
        Assert.Single(handler.Requests);
        Assert.Equal("/v1/capacities/" + CapacityId, handler.Requests[0].Path);
    }

    private static MicrosoftFabricApiClient CreateClient(HttpMessageHandler handler)
    {
        var httpClient = new HttpClient(handler)
        {
            BaseAddress = new Uri("https://api.fabric.microsoft.com/v1/")
        };
        var options = Options.Create(new MicrosoftFabricOptions
        {
            WorkspaceId = WorkspaceId,
            CapacityId = CapacityId,
            ExpectedWorkspaceName = "KoreNet"
        });
        return new MicrosoftFabricApiClient(
            new StaticHttpClientFactory(httpClient),
            new StaticTokenCredential(),
            options);
    }

    private static HttpResponseMessage Json(string body) => new(HttpStatusCode.OK)
    {
        Content = new StringContent(body, Encoding.UTF8, "application/json")
    };

    private sealed class StaticHttpClientFactory(HttpClient client) : IHttpClientFactory
    {
        public HttpClient CreateClient(string name) => client;
    }

    private sealed class StaticTokenCredential : TokenCredential
    {
        public override AccessToken GetToken(TokenRequestContext requestContext, CancellationToken cancellationToken) =>
            new("fabric-token", DateTimeOffset.UtcNow.AddMinutes(10));

        public override ValueTask<AccessToken> GetTokenAsync(
            TokenRequestContext requestContext,
            CancellationToken cancellationToken) =>
            ValueTask.FromResult(new AccessToken("fabric-token", DateTimeOffset.UtcNow.AddMinutes(10)));
    }

    private sealed class RoutingHandler(Func<HttpRequestMessage, HttpResponseMessage> responseFactory) : HttpMessageHandler
    {
        public List<(string Path, string? Authorization)> Requests { get; } = [];

        protected override Task<HttpResponseMessage> SendAsync(
            HttpRequestMessage request,
            CancellationToken cancellationToken)
        {
            Requests.Add((request.RequestUri!.PathAndQuery, request.Headers.Authorization?.ToString()));
            return Task.FromResult(responseFactory(request));
        }
    }
}