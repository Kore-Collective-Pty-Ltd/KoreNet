using System.Net;
using System.Text;
using FluentAssertions;
using KorePaymentMirror.Module.Config;
using KorePaymentMirror.Module.Models;
using KorePaymentMirror.Module.Services;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;
using Moq;
using Moq.Protected;
using Xunit;

namespace KorePaymentMirror.Module.Tests.Unit;

/// <summary>
/// Regression tests for the fail-closed KMA resolver client.
///
/// The previous implementation silently fell back to a SHA256-derived address on any
/// KMA failure. That would have minted mirror tokens to an EVM address whose private
/// key no party holds — permanently irrecoverable funds. These tests pin the new
/// behaviour: any KMA failure throws <see cref="KmaResolutionException"/> so the
/// orchestrator aborts the mint instead of producing unrecoverable balances.
/// </summary>
public class KmaResolverClientTests
{
    private static KmaResolverClient BuildClient(HttpResponseMessage? response, Exception? throwOnSend = null)
    {
        var handler = new Mock<HttpMessageHandler>(MockBehavior.Strict);
        var setup = handler.Protected()
            .Setup<Task<HttpResponseMessage>>("SendAsync",
                ItExpr.IsAny<HttpRequestMessage>(),
                ItExpr.IsAny<CancellationToken>());

        if (throwOnSend is not null)
        {
            setup.ThrowsAsync(throwOnSend);
        }
        else
        {
            setup.ReturnsAsync(response!);
        }

        var http = new HttpClient(handler.Object) { BaseAddress = new Uri("https://kma.test/") };
        var opts = Options.Create(new KorePaymentMirrorOptions
        {
            Kma = new KmaOptions { BaseUrl = "https://kma.test/", DefaultWalletFallback = true }
        });
        return new KmaResolverClient(Mock.Of<ILogger<KmaResolverClient>>(), http, opts);
    }

    [Fact]
    public async Task ResolveMirrorRecipientAsync_OnTransportFailure_ThrowsKmaResolutionException()
    {
        var client = BuildClient(null, throwOnSend: new HttpRequestException("connection refused"));

        var act = async () => await client.ResolveMirrorRecipientAsync("kore-id-1", "ZA-FNB-1234567890");

        var ex = await act.Should().ThrowAsync<KmaResolutionException>();
        ex.Which.CustomerKoreId.Should().Be("kore-id-1");
        ex.Which.DestinationBankAccount.Should().Be("ZA-FNB-1234567890");
        ex.Which.Message.Should().Contain("unreachable");
    }

    [Fact]
    public async Task ResolveMirrorRecipientAsync_OnCallerInitiatedCancellation_PropagatesOperationCanceledWithoutWrapping()
    {
        // Devin Review 📝 regression guard: *caller-initiated* cooperative cancellation
        // must flow through as OperationCanceledException rather than being reclassified
        // as a KMA outage (which would poison retry/alerting policies).
        var client = BuildClient(null, throwOnSend: new OperationCanceledException("ct fired"));
        using var cts = new CancellationTokenSource();
        cts.Cancel();

        var act = async () => await client.ResolveMirrorRecipientAsync("kore-id-1", "ZA-FNB-1", cts.Token);

        await act.Should().ThrowAsync<OperationCanceledException>();
    }

    [Fact]
    public async Task ResolveMirrorRecipientAsync_OnHttpClientInternalTimeout_StillWrapsAsKmaResolutionException()
    {
        // Devin Review 🔴 BUG-0001 regression guard: HttpClient's internal timeout
        // throws TaskCanceledException (a subclass of OperationCanceledException)
        // even though the *caller* never requested cancellation. Without the
        // `when (ct.IsCancellationRequested)` guard, this would be passed through as
        // a generic OperationCanceledException — bypassing the fail-closed
        // KmaResolutionException wrap, skipping the MintAborted.KmaResolutionFailed
        // audit + event, and surfacing as an unhandled 500 on the mint endpoint.
        // With the guard, an HTTP-timeout cancellation whose caller-ct is NOT
        // cancelled must still fail closed as a KmaResolutionException.
        var client = BuildClient(null, throwOnSend: new TaskCanceledException(
            "The request was canceled due to the configured HttpClient.Timeout of 100 seconds elapsing.",
            new TimeoutException("request timed out")));

        var act = async () => await client.ResolveMirrorRecipientAsync("kore-id-1", "ZA-FNB-1", CancellationToken.None);

        var ex = await act.Should().ThrowAsync<KmaResolutionException>();
        ex.Which.CustomerKoreId.Should().Be("kore-id-1");
        ex.Which.Message.Should().Contain("unreachable");
    }

    [Fact]
    public async Task ResolveMirrorRecipientAsync_OnNonSuccessStatus_DisposesHttpResponseMessage()
    {
        // Devin Review 📝 regression guard: the response (and its connection-pool
        // lease) must be disposed on the error throw-branch. If it leaks, the HTTP
        // connection pool can't recycle the underlying socket promptly.
        var response = new HttpResponseMessage(HttpStatusCode.InternalServerError)
        {
            Content = new TrackingStringContent("boom", Encoding.UTF8, "text/plain", out var content)
        };
        var client = BuildClient(response);

        var act = async () => await client.ResolveMirrorRecipientAsync("kore-id-1", "ZA-FNB-1");
        await act.Should().ThrowAsync<KmaResolutionException>();

        content.Disposed.Should().BeTrue("response Content must be disposed on the error throw-path");
    }

    private sealed class TrackingStringContent : StringContent
    {
        public bool Disposed { get; private set; }
        public TrackingStringContent(string content, Encoding encoding, string mediaType, out TrackingStringContent self)
            : base(content, encoding, mediaType)
        {
            self = this;
        }
        protected override void Dispose(bool disposing)
        {
            Disposed = true;
            base.Dispose(disposing);
        }
    }

    [Theory]
    [InlineData(HttpStatusCode.InternalServerError)]
    [InlineData(HttpStatusCode.BadGateway)]
    [InlineData(HttpStatusCode.NotFound)]
    [InlineData(HttpStatusCode.Unauthorized)]
    public async Task ResolveMirrorRecipientAsync_OnNonSuccessStatus_ThrowsKmaResolutionException(HttpStatusCode status)
    {
        var client = BuildClient(new HttpResponseMessage(status));

        var act = async () => await client.ResolveMirrorRecipientAsync("kore-id-1", "ZA-FNB-1");

        var ex = await act.Should().ThrowAsync<KmaResolutionException>();
        ex.Which.Message.Should().Contain(((int)status).ToString());
    }

    [Fact]
    public async Task ResolveMirrorRecipientAsync_OnMalformedJson_ThrowsKmaResolutionException()
    {
        var response = new HttpResponseMessage(HttpStatusCode.OK)
        {
            Content = new StringContent("{not-json", Encoding.UTF8, "application/json")
        };
        var client = BuildClient(response);

        var act = async () => await client.ResolveMirrorRecipientAsync("kore-id-1", "ZA-FNB-1");

        await act.Should().ThrowAsync<KmaResolutionException>();
    }

    [Fact]
    public async Task ResolveMirrorRecipientAsync_OnEmptyRecipient_ThrowsKmaResolutionException()
    {
        var response = new HttpResponseMessage(HttpStatusCode.OK)
        {
            Content = new StringContent(
                "{\"OnChainRecipient\":\"\",\"VaultPairedWallet\":null,\"KmaDefaultWallet\":\"0x0\",\"VaultPaired\":false}",
                Encoding.UTF8, "application/json")
        };
        var client = BuildClient(response);

        var act = async () => await client.ResolveMirrorRecipientAsync("kore-id-1", "ZA-FNB-1");

        var ex = await act.Should().ThrowAsync<KmaResolutionException>();
        ex.Which.Message.Should().Contain("empty");
    }

    [Fact]
    public async Task ResolveMirrorRecipientAsync_OnSuccessfulResponse_ReturnsResolvedRecipient()
    {
        var response = new HttpResponseMessage(HttpStatusCode.OK)
        {
            Content = new StringContent(
                "{\"OnChainRecipient\":\"0xabc0000000000000000000000000000000000001\","
                + "\"VaultPairedWallet\":\"0xabc0000000000000000000000000000000000001\","
                + "\"KmaDefaultWallet\":\"0xdef0000000000000000000000000000000000002\","
                + "\"VaultPaired\":true}",
                Encoding.UTF8, "application/json")
        };
        var client = BuildClient(response);

        var result = await client.ResolveMirrorRecipientAsync("kore-id-1", "ZA-FNB-1");

        result.OnChainRecipient.Should().Be("0xabc0000000000000000000000000000000000001");
        result.VaultPaired.Should().BeTrue();
        result.VaultPairedWallet.Should().Be("0xabc0000000000000000000000000000000000001");
        result.KmaDefaultWallet.Should().Be("0xdef0000000000000000000000000000000000002");
    }
}
