using System.Net;
using System.Net.Http.Json;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using KoreNet.JPM.CallbackUnifier.Endpoints;
using KoreNet.JPM.CallbackUnifier.Models;
using KoreNet.JPM.CallbackUnifier.Services;
using Microsoft.AspNetCore.Builder;
using Microsoft.AspNetCore.Hosting;
using Microsoft.AspNetCore.TestHost;
using Microsoft.Extensions.DependencyInjection;
using Moq;
using Xunit;

namespace KoreNet.JPM.Gateway.Tests;

/// <summary>
/// Verifies the counterparty callback ingress (MapCallbackIngress) against test doubles:
/// signed callbacks are durably archived before acknowledgement, unsigned/malformed
/// callbacks are dead-lettered rather than acknowledged, and an unconfigured signing
/// secret fails closed with 503. The endpoint is deliberately schema-agnostic — the
/// tests assert archive/verify behaviour, never a JPMorgan payload shape.
/// </summary>
public class CallbackIngressTests
{
    private const string TestSecret = "test-callback-signing-secret-0123456789abcdef";

    private sealed class RecordingArchive : ICallbackArchive
    {
        public List<ArchivedCallback> Appended { get; } = new();

        public Task InitializeAsync(CancellationToken ct = default) => Task.CompletedTask;

        public Task<string> AppendAsync(ArchivedCallback record, CancellationToken ct = default)
        {
            Appended.Add(record);
            return Task.FromResult(record.CallbackId);
        }

        public Task<ArchivedCallback?> GetByCorrelationIdAsync(string correlationId, CancellationToken ct = default)
            => Task.FromResult(Appended.LastOrDefault(r => r.CorrelationId == correlationId));

        public Task<ArchivedCallback?> GetByCallbackIdAsync(string callbackId, CancellationToken ct = default)
            => Task.FromResult(Appended.LastOrDefault(r => r.CallbackId == callbackId));

        public Task<ArchiveCounts> CountAsync(DateTime fromUtc, DateTime toUtc, CancellationToken ct = default)
            => Task.FromResult(new ArchiveCounts { Total = Appended.Count });
    }

    /// <summary>Test-only scheme: every request is authenticated, mirroring the
    /// authenticated-JWT requirement the production ingress enforces.</summary>
    private sealed class AlwaysAuthenticatedHandler
        : Microsoft.AspNetCore.Authentication.AuthenticationHandler<Microsoft.AspNetCore.Authentication.AuthenticationSchemeOptions>
    {
        public AlwaysAuthenticatedHandler(
            Microsoft.Extensions.Options.IOptionsMonitor<Microsoft.AspNetCore.Authentication.AuthenticationSchemeOptions> options,
            Microsoft.Extensions.Logging.ILoggerFactory logger,
            System.Text.Encodings.Web.UrlEncoder encoder)
            : base(options, logger, encoder)
        {
        }

        protected override Task<Microsoft.AspNetCore.Authentication.AuthenticateResult> HandleAuthenticateAsync()
            => Task.FromResult(Microsoft.AspNetCore.Authentication.AuthenticateResult.Success(
                new Microsoft.AspNetCore.Authentication.AuthenticationTicket(
                    new System.Security.Claims.ClaimsPrincipal(
                        new System.Security.Claims.ClaimsIdentity("test", "name", "role")),
                    "Test")));
    }

    private sealed class TestApp : IAsyncDisposable
    {
        public required WebApplication App { get; init; }
        public required HttpClient Client { get; init; }
        public required RecordingArchive Archive { get; init; }
        public required Mock<ICallbackUnifierService> Unifier { get; init; }

        public async ValueTask DisposeAsync()
        {
            Client.Dispose();
            await App.DisposeAsync();
        }
    }

    private static async Task<TestApp> CreateAppAsync(ICallbackSignatureVerifier? verifier = null)
    {
        var builder = WebApplication.CreateBuilder();
        builder.WebHost.UseTestServer();

        var archive = new RecordingArchive();
        var unifier = new Mock<ICallbackUnifierService>();
        unifier
            .Setup(u => u.ProcessCallbackAsync(It.IsAny<CallbackRequest>(), It.IsAny<CancellationToken>()))
            .ReturnsAsync(new CallbackResult { Success = true, CallbackId = "KORE-TEST" });

        builder.Services.AddSingleton<ICallbackArchive>(archive);
        builder.Services.AddSingleton<ICallbackSignatureVerifier>(
            verifier ?? new HmacCallbackSignatureVerifier(TestSecret));
        builder.Services.AddSingleton(unifier.Object);

        // Production requires a JWT bearer token; the test host stands in an always-
        // authenticated scheme so the signature-verification logic under test is what
        // decides accept/reject — authN posture is unchanged (still enforced).
        builder.Services
            .AddAuthentication("Test")
            .AddScheme<Microsoft.AspNetCore.Authentication.AuthenticationSchemeOptions, AlwaysAuthenticatedHandler>(
                "Test", _ => { });
        builder.Services.AddAuthorization();

        var app = builder.Build();
        app.UseAuthentication();
        app.UseAuthorization();
        app.MapCallbackIngress();
        await app.StartAsync();

        return new TestApp
        {
            App = app,
            Client = app.GetTestClient(),
            Archive = archive,
            Unifier = unifier
        };
    }

    private static StringContent SignedBody(object payload, out string signatureHex)
    {
        var json = JsonSerializer.Serialize(payload);
        var body = Encoding.UTF8.GetBytes(json);
        signatureHex = Convert.ToHexString(
            HMACSHA256.HashData(Encoding.UTF8.GetBytes(TestSecret), body)).ToLowerInvariant();
        return new StringContent(json, Encoding.UTF8, "application/json");
    }

    [Fact]
    public async Task SignedCallback_IsAccepted_AndArchivedBeforeRouting()
    {
        await using var t = await CreateAppAsync();

        // Capture how many records were durable at the moment routing ran — proves
        // archive-before-ack ordering rather than archive-after-response.
        var archiveCountAtRouting = -1;
        t.Unifier
            .Setup(u => u.ProcessCallbackAsync(It.IsAny<CallbackRequest>(), It.IsAny<CancellationToken>()))
            .Callback(() => archiveCountAtRouting = t.Archive.Appended.Count)
            .ReturnsAsync(new CallbackResult { Success = true, CallbackId = "KORE-TEST" });

        var content = SignedBody(new { correlationId = "corr-accept-1", transactionId = "txn-1" }, out var sig);
        using var request = new HttpRequestMessage(HttpMethod.Post, "/api/v1/callbacks") { Content = content };
        request.Headers.TryAddWithoutValidation("X-Signature", sig);

        var response = await t.Client.SendAsync(request);

        Assert.Equal(HttpStatusCode.Accepted, response.StatusCode);
        var archived = Assert.Single(t.Archive.Appended);
        Assert.Equal(CallbackDisposition.Accepted, archived.Disposition);
        Assert.Equal("corr-accept-1", archived.CorrelationId);
        Assert.Equal("HMAC-SHA256", archived.SignatureAlgorithm);
        Assert.Equal(1, archiveCountAtRouting);
        t.Unifier.Verify(u => u.ProcessCallbackAsync(It.IsAny<CallbackRequest>(), It.IsAny<CancellationToken>()), Times.Once);
    }

    [Fact]
    public async Task UnsignedCallback_IsDeadLettered_NotAcknowledged()
    {
        await using var t = await CreateAppAsync();

        var response = await t.Client.PostAsync(
            "/api/v1/callbacks",
            new StringContent("{\"correlationId\":\"corr-unsigned\"}", Encoding.UTF8, "application/json"));

        Assert.Equal(HttpStatusCode.Unauthorized, response.StatusCode);
        var archived = Assert.Single(t.Archive.Appended);
        Assert.Equal(CallbackDisposition.DeadLettered, archived.Disposition);
        Assert.Equal("signature-header-absent", archived.DeadLetterReason);
        t.Unifier.Verify(
            u => u.ProcessCallbackAsync(It.IsAny<CallbackRequest>(), It.IsAny<CancellationToken>()),
            Times.Never);
    }

    [Fact]
    public async Task MalformedSignature_IsDeadLettered_NotAcknowledged()
    {
        await using var t = await CreateAppAsync();

        using var request = new HttpRequestMessage(HttpMethod.Post, "/api/v1/callback")
        {
            Content = new StringContent("{\"correlationId\":\"corr-badsig\"}", Encoding.UTF8, "application/json")
        };
        request.Headers.TryAddWithoutValidation("X-Signature", "not-hex-at-all");

        var response = await t.Client.SendAsync(request);

        Assert.Equal(HttpStatusCode.Unauthorized, response.StatusCode);
        var archived = Assert.Single(t.Archive.Appended);
        Assert.Equal(CallbackDisposition.DeadLettered, archived.Disposition);
        Assert.Equal("signature-not-hex", archived.DeadLetterReason);
    }

    [Fact]
    public async Task UnconfiguredSecret_FailsClosedWith503()
    {
        await using var t = await CreateAppAsync(new HmacCallbackSignatureVerifier(null));

        var content = SignedBody(new { correlationId = "corr-nosecret" }, out var sig);
        using var request = new HttpRequestMessage(HttpMethod.Post, "/api/v1/callbacks") { Content = content };
        request.Headers.TryAddWithoutValidation("X-Signature", sig);

        var response = await t.Client.SendAsync(request);

        Assert.Equal(HttpStatusCode.ServiceUnavailable, response.StatusCode);
        var archived = Assert.Single(t.Archive.Appended);
        Assert.Equal(CallbackDisposition.DeadLettered, archived.Disposition);
        Assert.Equal("signing-secret-unconfigured", archived.DeadLetterReason);
        t.Unifier.Verify(
            u => u.ProcessCallbackAsync(It.IsAny<CallbackRequest>(), It.IsAny<CancellationToken>()),
            Times.Never);
    }

    [Fact]
    public async Task GetByCorrelationId_ReturnsArchivedRecord_And404ForUnknown()
    {
        await using var t = await CreateAppAsync();

        var content = SignedBody(new { correlationId = "corr-read" }, out var sig);
        using var post = new HttpRequestMessage(HttpMethod.Post, "/api/v1/callbacks") { Content = content };
        post.Headers.TryAddWithoutValidation("X-Signature", sig);
        Assert.Equal(HttpStatusCode.Accepted, (await t.Client.SendAsync(post)).StatusCode);

        var found = await t.Client.GetAsync("/api/v1/callbacks/corr-read");
        Assert.Equal(HttpStatusCode.OK, found.StatusCode);
        var body = await found.Content.ReadAsStringAsync();
        Assert.Contains("corr-read", body);
        Assert.Contains("\"disposition\":\"accepted\"", body);

        var missing = await t.Client.GetAsync("/api/v1/callbacks/does-not-exist");
        Assert.Equal(HttpStatusCode.NotFound, missing.StatusCode);
    }
}
