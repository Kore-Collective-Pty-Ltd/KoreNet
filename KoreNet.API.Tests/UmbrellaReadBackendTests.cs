using System.Net;
using Microsoft.AspNetCore.Http;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Logging.Abstractions;
using UmbrellaApi;
using Xunit;
using Moq;
using Azure.Messaging.ServiceBus;
using System.Text.Json;

namespace KoreNet.API.Tests;

public sealed class UmbrellaReadBackendTests
{
    private static readonly ServiceProvider Services = new ServiceCollection().AddLogging().AddOptions().BuildServiceProvider();

    private static DefaultHttpContext Context(string? bearer = "Bearer test-only")
    {
        var context = new DefaultHttpContext { RequestServices = Services, TraceIdentifier = "test-correlation" };
        context.Response.Body = new MemoryStream();
        if (bearer is not null) context.Request.Headers.Authorization = bearer;
        return context;
    }

    private static ReadBackend Backend(HttpClient client, string? url = "https://trusted.example") => new(client,
        new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string, string?> { ["UMBRELLA_READ_API_URL"] = url }).Build(),
        NullLogger<ReadBackend>.Instance, Mock.Of<IFailureAudit>(sink => sink.RecordAsync(It.IsAny<string>(), It.IsAny<string>()) == Task.FromResult("DELIVERED")));

    [Fact]
    public async Task QueuePreservesPayloadAndDelegatedHeadersOnly()
    {
        const string payload = "[{\"amount\":\"10.5000\",\"status\":\"Pending\"}]";
        var handler = new Handler(HttpStatusCode.OK, payload);
        using var client = new HttpClient(handler);
        var context = Context();
        context.Request.Headers["X-Tenant-Id"] = "tenant-a";
        context.Request.Headers["X-Tenant-Slug"] = "tenant-slug";
        context.Request.Headers.Cookie = "must-not-forward";
        context.Request.Headers["X-Internal-Token"] = "must-not-forward";
        context.Request.QueryString = new QueryString("?limit=10");
        await (await Backend(client).ApprovalQueue(context)).ExecuteAsync(context);
        Assert.Equal(200, context.Response.StatusCode);
        Assert.Equal("https://trusted.example/api/v1/approvals/queue?limit=10", handler.Uri);
        Assert.Equal("Bearer test-only", handler.Headers["Authorization"]);
        Assert.Equal("tenant-a", handler.Headers["X-Tenant-Id"]);
        Assert.Equal("test-correlation", handler.Headers["X-Correlation-ID"]);
        Assert.False(handler.Headers.ContainsKey("Cookie"));
        Assert.False(handler.Headers.ContainsKey("X-Internal-Token"));
        context.Response.Body.Position = 0;
        Assert.Equal(payload, await new StreamReader(context.Response.Body).ReadToEndAsync());
        Assert.Equal("no-store", context.Response.Headers.CacheControl);
    }

    [Theory]
    [InlineData(null)]
    [InlineData("Basic test")]
    [InlineData("Bearer")]
    public async Task MissingOrWrongAuthenticationNeverContactsBackend(string? bearer)
    {
        var handler = new Handler(HttpStatusCode.OK, "[]");
        using var client = new HttpClient(handler);
        var context = Context(bearer);
        await (await Backend(client).ApprovalQueue(context)).ExecuteAsync(context);
        Assert.Equal(401, context.Response.StatusCode);
        Assert.Equal(0, handler.Calls);
    }

    [Theory]
    [InlineData(null)]
    [InlineData("http://trusted.example")]
    [InlineData("https://user:pass@trusted.example")]
    [InlineData("https://trusted.example/private")]
    [InlineData("https://trusted.example/?token=bad")]
    public async Task InvalidUpstreamConfigurationFailsBeforeSending(string? url)
    {
        var handler = new Handler(HttpStatusCode.OK, "[]");
        using var client = new HttpClient(handler);
        var context = Context();
        await (await Backend(client, url).ApprovalQueue(context)).ExecuteAsync(context);
        Assert.Equal(503, context.Response.StatusCode);
        Assert.Equal(0, handler.Calls);
    }

    [Theory]
    [InlineData("?limit=0")]
    [InlineData("?limit=101")]
    [InlineData("?limit=1&limit=2")]
    [InlineData("?url=https://other.example")]
    public async Task QueryCannotExpandTheReadRequest(string query)
    {
        var handler = new Handler(HttpStatusCode.OK, "[]");
        using var client = new HttpClient(handler);
        var context = Context();
        context.Request.QueryString = new QueryString(query);
        await (await Backend(client).ApprovalQueue(context)).ExecuteAsync(context);
        Assert.Equal(400, context.Response.StatusCode);
        Assert.Equal(0, handler.Calls);
    }

    [Theory]
    [InlineData(401, 401)]
    [InlineData(403, 403)]
    [InlineData(404, 404)]
    [InlineData(429, 429)]
    [InlineData(302, 502)]
    [InlineData(500, 502)]
    public async Task UpstreamFailuresNeverBecomeSuccess(int status, int expected)
    {
        using var client = new HttpClient(new Handler((HttpStatusCode)status, "[]"));
        var context = Context();
        await (await Backend(client).ApprovalQueue(context)).ExecuteAsync(context);
        Assert.Equal(expected, context.Response.StatusCode);
    }

    [Theory]
    [InlineData("{}", "application/json")]
    [InlineData("<html>login</html>", "text/html")]
    [InlineData("not json", "application/json")]
    public async Task InvalidPayloadIsRejected(string body, string contentType)
    {
        using var client = new HttpClient(new Handler(HttpStatusCode.OK, body, contentType));
        var context = Context();
        await (await Backend(client).ApprovalQueue(context)).ExecuteAsync(context);
        Assert.Equal(502, context.Response.StatusCode);
    }

    [Fact]
    public async Task OversizedPayloadIsRejected()
    {
        using var client = new HttpClient(new Handler(HttpStatusCode.OK, new string(' ', 2 * 1024 * 1024 + 1)));
        var context = Context();
        await (await Backend(client).ApprovalQueue(context)).ExecuteAsync(context);
        Assert.Equal(502, context.Response.StatusCode);
    }

    [Theory]
    [InlineData("../other", 400)]
    [InlineData("job/other", 400)]
    [InlineData("job-123_ab", 200)]
    public async Task EvidenceJobUsesOnlyValidatedIdentifiers(string job, int expected)
    {
        var handler = new Handler(HttpStatusCode.OK, "{\"status\":\"pending\"}");
        using var client = new HttpClient(handler);
        var context = Context();
        await (await Backend(client).EvidenceJob(context, job)).ExecuteAsync(context);
        Assert.Equal(expected, context.Response.StatusCode);
        Assert.Equal(expected == 200 ? 1 : 0, handler.Calls);
        if (expected == 200) Assert.EndsWith("/api/v1/ops/evidence/jobs/" + job, handler.Uri);
    }

    [Fact]
    public async Task MultipleTenantValuesFailBeforeSending()
    {
        var handler = new Handler(HttpStatusCode.OK, "[]");
        using var client = new HttpClient(handler);
        var context = Context();
        context.Request.Headers["X-Tenant-Id"] = new Microsoft.Extensions.Primitives.StringValues(["tenant-a", "tenant-b"]);
        await (await Backend(client).ApprovalQueue(context)).ExecuteAsync(context);
        Assert.Equal(400, context.Response.StatusCode);
        Assert.Equal(0, handler.Calls);
    }

    [Fact]
    public async Task UpstreamTimeoutIs502()
    {
        using var client = new HttpClient(new FailingHandler());
        var context = Context();
        await (await Backend(client).ApprovalQueue(context)).ExecuteAsync(context);
        Assert.Equal(502, context.Response.StatusCode);
    }

    [Fact]
    public async Task ClientCancellationPropagates()
    {
        using var client = new HttpClient(new FailingHandler());
        var context = Context();
        using var cancellation = new CancellationTokenSource();
        cancellation.Cancel();
        context.RequestAborted = cancellation.Token;
        await Assert.ThrowsAnyAsync<OperationCanceledException>(() => Backend(client).ApprovalQueue(context));
    }

    private sealed class FailingHandler : HttpMessageHandler
    {
        protected override Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken cancellationToken) =>
            Task.FromException<HttpResponseMessage>(new TaskCanceledException("test timeout"));
    }

    [Theory]
    [InlineData("DELIVERED")]
    [InlineData("NOT_CONFIGURED")]
    [InlineData("FAILED")]
    public async Task ReadFailureKeeps502AndReportsAuditDelivery(string delivery)
    {
        var sink = new Mock<IFailureAudit>();
        sink.Setup(value => value.RecordAsync("test-correlation", It.IsAny<string>())).ReturnsAsync(delivery);
        using var client = new HttpClient(new Handler(HttpStatusCode.InternalServerError, "sensitive upstream body"));
        var context = Context();
        var backend = new ReadBackend(client, new ConfigurationBuilder().AddInMemoryCollection(
            new Dictionary<string, string?> { ["UMBRELLA_READ_API_URL"] = "https://trusted.example" }).Build(),
            NullLogger<ReadBackend>.Instance, sink.Object);
        await (await backend.ApprovalQueue(context)).ExecuteAsync(context);
        Assert.Equal(502, context.Response.StatusCode);
        Assert.Equal(delivery, context.Response.Headers["X-Audit-Delivery"]);
        sink.Verify(value => value.RecordAsync("test-correlation", "InvalidDataException"), Times.Once);
    }

    [Fact]
    public async Task AuditPublishesOnlySafeMetadata()
    {
        ServiceBusMessage? sent = null;
        var sender = new Mock<ServiceBusSender>();
        sender.Setup(value => value.SendMessageAsync(It.IsAny<ServiceBusMessage>(), It.IsAny<CancellationToken>()))
            .Callback<ServiceBusMessage, CancellationToken>((message, token) => { sent = message; Assert.True(token.CanBeCanceled); })
            .Returns(Task.CompletedTask);
        await using var sink = new FailureAudit(sender.Object, "00000000-0000-4000-8000-000000000001", NullLogger<FailureAudit>.Instance);
        Assert.Equal("DELIVERED", await sink.RecordAsync("trace-123", "HttpRequestException"));
        Assert.NotNull(sent);
        Assert.Equal("trace-123", sent.CorrelationId);
        Assert.Equal("umbrella.read.failed", sent.Subject);
        var body = JsonDocument.Parse(sent.Body.ToString()).RootElement;
        Assert.Equal(new[] { "eventId", "eventType", "source", "severity", "timestampUtc", "correlationId", "causationId", "tenantId", "error" },
            body.EnumerateObject().Select(item => item.Name));
        Assert.Equal(sent.MessageId, body.GetProperty("eventId").GetString());
        Assert.Equal("trace-123", body.GetProperty("causationId").GetString());
        Assert.Equal("korenet-infrastructure-errors", FailureAudit.Topic);
    }

    [Theory]
    [InlineData(null, null)]
    [InlineData("https://namespace.servicebus.windows.net", "00000000-0000-4000-8000-000000000001")]
    [InlineData("namespace.other.example", "00000000-0000-4000-8000-000000000001")]
    [InlineData("namespace.servicebus.windows.net", "invalid")]
    public async Task InvalidAuditConfigurationCannotClaimDelivery(string? host, string? tenant)
    {
        var configuration = new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string, string?>
        { ["UMBRELLA_AUDIT_NAMESPACE"] = host, ["UMBRELLA_AUDIT_TENANT_ID"] = tenant }).Build();
        await using var sink = new FailureAudit(configuration, NullLogger<FailureAudit>.Instance);
        Assert.Equal("NOT_CONFIGURED", await sink.RecordAsync("trace-123", "HttpRequestException"));
    }

    [Fact]
    public async Task BrokerFailureCannotClaimDelivery()
    {
        var sender = new Mock<ServiceBusSender>();
        sender.Setup(value => value.SendMessageAsync(It.IsAny<ServiceBusMessage>(), It.IsAny<CancellationToken>()))
            .ThrowsAsync(new InvalidOperationException("sensitive transport detail"));
        await using var sink = new FailureAudit(sender.Object, "00000000-0000-4000-8000-000000000001", NullLogger<FailureAudit>.Instance);
        Assert.Equal("FAILED", await sink.RecordAsync("trace-123", "HttpRequestException"));
    }

    private sealed class Handler(HttpStatusCode status, string body, string contentType = "application/json") : HttpMessageHandler
    {
        public int Calls { get; private set; }
        public string? Uri { get; private set; }
        public Dictionary<string, string> Headers { get; } = new(StringComparer.OrdinalIgnoreCase);
        protected override Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken cancellationToken)
        {
            Calls++;
            Uri = request.RequestUri!.AbsoluteUri;
            Assert.Equal(HttpMethod.Get, request.Method);
            foreach (var header in request.Headers) Headers[header.Key] = string.Join(",", header.Value);
            return Task.FromResult(new HttpResponseMessage(status) { Content = new StringContent(body, System.Text.Encoding.UTF8, contentType) });
        }
    }
}