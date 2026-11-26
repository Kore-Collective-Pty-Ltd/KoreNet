using System.Net;
using System.Net.Http;
using System.Net.Http.Json;
using System.Threading;
using System.Threading.Tasks;
using OmegaOmega.KoreNet.Core.Domain;
using OmegaOmega.KoreNet.Infrastructure.Services;
using Xunit;

namespace OmegaOmega.KoreNet.Tests;

public class VisibilityServiceTests
{
    [Fact]
    public async Task GetByStatusAsync_FiltersCorrectly()
    {
        var visibleRecord = new VisibilityRecord { BankName = "Unit-test fixture A", Status = VisibilityStatus.VisibleToCustomer };
        var pendingRecord = new VisibilityRecord { BankName = "Unit-test fixture B", Status = VisibilityStatus.SyncPending };
        using var handler = new StubHandler(request =>
        {
            Assert.EndsWith("/visibility/records", request.RequestUri!.AbsolutePath);
            var query = request.RequestUri.Query;
            Assert.True(query == "" || query == "?status=VisibleToCustomer");
            return new HttpResponseMessage(HttpStatusCode.OK)
            {
                Content = JsonContent.Create(query == ""
                    ? new[] { visibleRecord, pendingRecord }
                    : new[] { visibleRecord })
            };
        });
        using var client = new HttpClient(handler);
        var svc = new ApiVisibilityService(httpClient: client);

        var all = await svc.GetAllAsync();
        Assert.Equal(2, all.Count);
        Assert.Contains(all, r => r.Status == VisibilityStatus.SyncPending);

        var visible = await svc.GetByStatusAsync(VisibilityStatus.VisibleToCustomer);
        var record = Assert.Single(visible);
        Assert.Equal(VisibilityStatus.VisibleToCustomer, record.Status);
        Assert.Equal(2, handler.RequestCount);
    }

    [Theory]
    [InlineData(HttpStatusCode.Unauthorized)]
    [InlineData(HttpStatusCode.Forbidden)]
    [InlineData(HttpStatusCode.ServiceUnavailable)]
    public async Task UnavailableApi_ReturnsNoVisibilityRecords(HttpStatusCode status)
    {
        using var handler = new StubHandler(_ => new HttpResponseMessage(status));
        using var client = new HttpClient(handler);
        var svc = new ApiVisibilityService(httpClient: client);

        Assert.Empty(await svc.GetAllAsync());
        Assert.Empty(await svc.GetByStatusAsync(VisibilityStatus.VisibleToCustomer));
        Assert.Equal(2, handler.RequestCount);
    }

    private sealed class StubHandler(System.Func<HttpRequestMessage, HttpResponseMessage> respond) : HttpMessageHandler
    {
        public int RequestCount { get; private set; }

        protected override Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken cancellationToken)
        {
            cancellationToken.ThrowIfCancellationRequested();
            RequestCount++;
            return Task.FromResult(respond(request));
        }
    }
}
