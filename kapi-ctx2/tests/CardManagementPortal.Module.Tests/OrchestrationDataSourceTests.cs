using System.Net;
using System.Text.Json;
using CardManagementPortal.Module.Controllers;
using CardManagementPortal.Module.Services;
using Microsoft.AspNetCore.Http;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace CardManagementPortal.Module.Tests;

public sealed class OrchestrationDataSourceTests
{
    [Fact]
    public async Task MonitoringUsesCanonicalInventoryForCrmTreasuryAndSwift()
    {
        var sources = new[]
        {
            Source("crm", "CRM", "CRMAPI", "https://crm.korenet.cloud/health"),
            Source("treasury", "Treasury", "TreasuryAPI", "https://treasury.korenet.cloud/health"),
            Source("swift-dashboard", "SWIFT Dashboard", "SwiftDashboardAPI", "https://swift.korenet.cloud/health"),
        };
        var inventory = new TestInventoryCatalog(sources);
        var factory = new RecordingHttpClientFactory();
        var controller = new OrchestrationBFFController(
            factory,
            NullLogger<OrchestrationBFFController>.Instance,
            new ConfigurationBuilder().Build(),
            inventory)
        {
            ControllerContext = new ControllerContext { HttpContext = new DefaultHttpContext() }
        };

        var result = Assert.IsType<OkObjectResult>(
            await controller.GetDataSources(TestContext.Current.CancellationToken));
        using var json = JsonDocument.Parse(JsonSerializer.Serialize(
            result.Value,
            new JsonSerializerOptions(JsonSerializerDefaults.Web)));
        var monitored = json.RootElement.GetProperty("sources")
            .EnumerateArray()
            .Select(item => item.GetProperty("id").GetString()!)
            .ToArray();

        Assert.Equal(["crm", "treasury", "swift-dashboard"], monitored);
        Assert.Equal(
            sources.Select(source => source.Signals.Single().Url),
            factory.Requests.Select(request => request.ToString()));
    }

    private static DataSourceInventoryItem Source(
        string key,
        string name,
        string clientName,
        string healthUrl) => new(
            key,
            name,
            "Operations",
            clientName,
            $"{key.ToUpperInvariant()}_URL",
            healthUrl[..healthUrl.LastIndexOf('/')],
            healthUrl,
            [new DataSourceSignal("health", healthUrl)],
            "REVIEWED_DEFAULT",
            "CONFIGURED",
            "test");

    private sealed class TestInventoryCatalog(IReadOnlyList<DataSourceInventoryItem> sources)
        : IKcmProjectInventoryCatalog
    {
        public KcmProjectInventorySnapshot GetSnapshot() => new(
            [],
            sources,
            [],
            [],
            new InventoryCounts(0, sources.Count, 0, 0),
            "MISSING",
            "No equipment records");
    }

    private sealed class RecordingHttpClientFactory : IHttpClientFactory
    {
        public List<Uri> Requests { get; } = [];

        public HttpClient CreateClient(string name) => new(new Handler(request =>
        {
            Requests.Add(request.RequestUri!);
            return new HttpResponseMessage(HttpStatusCode.OK);
        }));
    }

    private sealed class Handler(Func<HttpRequestMessage, HttpResponseMessage> response)
        : HttpMessageHandler
    {
        protected override Task<HttpResponseMessage> SendAsync(
            HttpRequestMessage request,
            CancellationToken cancellationToken) => Task.FromResult(response(request));
    }
}