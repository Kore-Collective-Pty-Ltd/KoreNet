using System.Net;
using System.Text.Json;
using KoreNet.API.Services;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using Xunit;

namespace KoreNet.API.Tests;

public sealed class PostPaymentReportServiceTests
{
    [Fact]
    public async Task ExecuteAsync_BackendUnavailable_ReturnsExplicitFailure()
    {
        var service = CreateService(HttpStatusCode.ServiceUnavailable);

        var result = JsonSerializer.SerializeToElement(await service.ExecuteAsync("generate", new()));

        Assert.False(result.GetProperty("success").GetBoolean());
        Assert.Equal("UNKNOWN", result.GetProperty("status").GetString());
        Assert.Equal("report_service_unavailable", result.GetProperty("reason").GetString());
    }

    [Fact]
    public async Task GetStatusAsync_BackendUnavailable_DoesNotClaimActive()
    {
        var service = CreateService(HttpStatusCode.ServiceUnavailable);

        var result = JsonSerializer.SerializeToElement(await service.GetStatusAsync("report/unsafe"));

        Assert.Equal("UNKNOWN", result.GetProperty("status").GetString());
    }

    [Fact]
    public async Task ValidateAsync_BackendUnavailable_DoesNotClaimValid()
    {
        var service = CreateService(HttpStatusCode.ServiceUnavailable);

        Assert.False(await service.ValidateAsync("report-001"));
    }

    [Fact]
    public async Task GetHealthAsync_BackendUnavailable_DoesNotClaimHealthy()
    {
        var service = CreateService(HttpStatusCode.ServiceUnavailable);

        var result = JsonSerializer.SerializeToElement(await service.GetHealthAsync());

        Assert.Equal("UNKNOWN", result.GetProperty("status").GetString());
    }

    private static PostPaymentReportService CreateService(HttpStatusCode statusCode)
    {
        var handler = new StaticResponseHandler(statusCode);
        var factory = new Mock<IHttpClientFactory>();
        factory.Setup(item => item.CreateClient(It.IsAny<string>()))
            .Returns(() => new HttpClient(handler, disposeHandler: false));

        var configuration = new ConfigurationBuilder()
            .AddInMemoryCollection(new Dictionary<string, string?>
            {
                ["PostPaymentReport:BaseUrl"] = "https://reports.internal"
            })
            .Build();

        return new PostPaymentReportService(
            NullLogger<PostPaymentReportService>.Instance,
            factory.Object,
            configuration);
    }

    private sealed class StaticResponseHandler(HttpStatusCode statusCode) : HttpMessageHandler
    {
        protected override Task<HttpResponseMessage> SendAsync(
            HttpRequestMessage request,
            CancellationToken cancellationToken) =>
            Task.FromResult(new HttpResponseMessage(statusCode));
    }
}