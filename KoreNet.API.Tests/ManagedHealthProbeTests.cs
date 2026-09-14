using System.Net;
using Xunit;
using Probe = KoreNet.API.HealthProbe.Program;

namespace KoreNet.API.Tests;

public sealed class ManagedHealthProbeTests
{
    [Theory]
    [InlineData(200, 0)]
    [InlineData(204, 0)]
    [InlineData(301, 1)]
    [InlineData(401, 1)]
    [InlineData(403, 1)]
    [InlineData(500, 1)]
    [InlineData(503, 1)]
    public async Task OnlySuccessfulHealthResponsesPass(int status, int expected)
    {
        using var client = new HttpClient(new ResponseHandler((HttpStatusCode)status));
        Assert.Equal(expected, await Probe.CheckAsync(client, CancellationToken.None));
    }

    [Fact]
    public async Task ConnectionFailureFailsClosed()
    {
        using var client = new HttpClient(new ResponseHandler(0, new HttpRequestException("offline")));
        Assert.Equal(1, await Probe.CheckAsync(client, CancellationToken.None));
    }

    [Fact]
    public async Task DeadlineFailsClosed()
    {
        using var client = new HttpClient(new ResponseHandler(0, new TaskCanceledException("deadline")));
        Assert.Equal(1, await Probe.CheckAsync(client, CancellationToken.None));
    }

    [Fact]
    public async Task ArbitraryTargetsCannotBeProvided()
    {
        Assert.Equal(2, await Probe.Main(["https://example.invalid"]));
    }

    private sealed class ResponseHandler(HttpStatusCode status, Exception? error = null) : HttpMessageHandler
    {
        protected override Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken cancellationToken)
        {
            Assert.Equal("http://127.0.0.1:8080/health/live", request.RequestUri!.AbsoluteUri);
            Assert.Equal(HttpMethod.Get, request.Method);
            return error is null
                ? Task.FromResult(new HttpResponseMessage(status))
                : Task.FromException<HttpResponseMessage>(error);
        }
    }
}