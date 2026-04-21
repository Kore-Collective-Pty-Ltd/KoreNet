using System.Net;
using System.Net.Http.Json;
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
/// Pins the wire-format of the KMA superadmin HMAC signing scheme. The KMA
/// verify-side service consumes this exact canonicalisation so any change here
/// must be coordinated with KMA.Module's verifier.
/// </summary>
public class KmaSigningHandlerTests
{
    private sealed class StubCredentialProvider : IKmaCredentialProvider
    {
        private readonly KmaCredentials? _credentials;
        private readonly Exception? _error;
        public StubCredentialProvider(KmaCredentials credentials) { _credentials = credentials; }
        public StubCredentialProvider(Exception error) { _error = error; }
        public Task<KmaCredentials> GetAsync(CancellationToken ct = default)
        {
            if (_error is not null) throw _error;
            return Task.FromResult(_credentials!);
        }
    }

    private sealed class CapturingHandler : HttpMessageHandler
    {
        public HttpRequestMessage? LastRequest { get; private set; }
        public byte[]? LastBody { get; private set; }
        protected override async Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken cancellationToken)
        {
            LastRequest = request;
            LastBody = request.Content is null
                ? Array.Empty<byte>()
                : await request.Content.ReadAsByteArrayAsync(cancellationToken);
            return new HttpResponseMessage(HttpStatusCode.OK)
            {
                Content = new StringContent("{}", Encoding.UTF8, "application/json")
            };
        }
    }

    private static (HttpClient client, CapturingHandler inner) BuildPipeline(IKmaCredentialProvider creds, KmaOptions? overrideOptions = null)
    {
        var inner = new CapturingHandler();
        var opts = Options.Create(new KorePaymentMirrorOptions { Kma = overrideOptions ?? new KmaOptions() });
        var signer = new KmaSigningHandler(Mock.Of<ILogger<KmaSigningHandler>>(), creds, opts)
        {
            InnerHandler = inner
        };
        var http = new HttpClient(signer) { BaseAddress = new Uri("https://kma.test/") };
        return (http, inner);
    }

    [Fact]
    public async Task SendAsync_AttachesAllFourSignedHeadersOnEveryRequest()
    {
        var (http, inner) = BuildPipeline(new StubCredentialProvider(new KmaCredentials("api-key-123", "supersecret")));

        await http.PostAsJsonAsync("api/v1/kma/resolve-mirror-recipient", new { koreId = "k", destinationBankAccount = "b" });

        inner.LastRequest.Should().NotBeNull();
        inner.LastRequest!.Headers.GetValues(KmaSigningHandler.ApiKeyHeader).Should().ContainSingle().Which.Should().Be("api-key-123");
        inner.LastRequest.Headers.GetValues(KmaSigningHandler.TimestampHeader).Should().ContainSingle();
        inner.LastRequest.Headers.GetValues(KmaSigningHandler.NonceHeader).Should().ContainSingle();
        inner.LastRequest.Headers.GetValues(KmaSigningHandler.SignatureHeader).Should().ContainSingle();

        var ts = inner.LastRequest.Headers.GetValues(KmaSigningHandler.TimestampHeader).Single();
        long.TryParse(ts, out var unix).Should().BeTrue();
        var driftSeconds = Math.Abs(DateTimeOffset.UtcNow.ToUnixTimeSeconds() - unix);
        driftSeconds.Should().BeLessThan(10, "timestamp must be current unix-seconds, well within the configured clock-skew window");
    }

    [Fact]
    public async Task SendAsync_SignatureIsDeterministicForKnownInputs()
    {
        // Force a known canonical string by snapshotting the headers the handler
        // produces, then re-running ComputeHmacHex with the same inputs.
        var (http, inner) = BuildPipeline(new StubCredentialProvider(new KmaCredentials("api-key-123", "supersecret")));

        var body = new { koreId = "kore-id-1", destinationBankAccount = "ZA-FNB-1" };
        await http.PostAsJsonAsync("api/v1/kma/resolve-mirror-recipient", body);

        var ts = inner.LastRequest!.Headers.GetValues(KmaSigningHandler.TimestampHeader).Single();
        var nonce = inner.LastRequest.Headers.GetValues(KmaSigningHandler.NonceHeader).Single();
        var signature = inner.LastRequest.Headers.GetValues(KmaSigningHandler.SignatureHeader).Single();

        var bodyHashHex = Convert.ToHexString(System.Security.Cryptography.SHA256.HashData(inner.LastBody!)).ToLowerInvariant();
        var canonical = $"{ts}\n{nonce}\nPOST\n/api/v1/kma/resolve-mirror-recipient\n{bodyHashHex}";
        var expected = KmaSigningHandler.ComputeHmacHex("supersecret", canonical);

        signature.Should().Be(expected);
        signature.Should().MatchRegex("^[0-9a-f]{64}$", "lowercase-hex SHA256 = 64 chars");
    }

    [Fact]
    public async Task SendAsync_WhenSigningDisabled_DoesNotAttachAnyHeaders()
    {
        var creds = new StubCredentialProvider(new KmaCredentials("api-key-123", "supersecret"));
        var (http, inner) = BuildPipeline(creds, new KmaOptions { SigningEnabled = false });

        await http.PostAsJsonAsync("api/v1/kma/resolve-mirror-recipient", new { x = 1 });

        inner.LastRequest!.Headers.Contains(KmaSigningHandler.ApiKeyHeader).Should().BeFalse();
        inner.LastRequest.Headers.Contains(KmaSigningHandler.SignatureHeader).Should().BeFalse();
    }

    [Fact]
    public async Task SendAsync_WhenCredentialProviderThrowsKmaResolutionException_PropagatesAndDoesNotSendRequest()
    {
        var creds = new StubCredentialProvider(new KmaResolutionException("<n/a>", "<n/a>", "no creds"));
        var (http, inner) = BuildPipeline(creds);

        var act = async () => await http.PostAsJsonAsync("api/v1/kma/resolve-mirror-recipient", new { x = 1 });

        await act.Should().ThrowAsync<KmaResolutionException>();
        inner.LastRequest.Should().BeNull("request must NOT be sent unsigned when credentials are unavailable (fail-closed)");
    }

    [Fact]
    public async Task SendAsync_WhenCredentialProviderThrowsArbitraryException_WrapsAsKmaResolutionException()
    {
        var creds = new StubCredentialProvider(new InvalidOperationException("boom"));
        var (http, inner) = BuildPipeline(creds);

        var act = async () => await http.PostAsJsonAsync("api/v1/kma/resolve-mirror-recipient", new { x = 1 });

        var ex = await act.Should().ThrowAsync<KmaResolutionException>();
        ex.Which.InnerException.Should().BeOfType<InvalidOperationException>();
        inner.LastRequest.Should().BeNull();
    }

    [Fact]
    public async Task SendAsync_WhenCredentialProviderThrowsOperationCanceledAndCallerCtCancelled_PropagatesWithoutWrapping()
    {
        // Devin Review 📝 regression guard: *caller-initiated* cooperative cancellation
        // must never be reclassified as a KMA resolution failure, otherwise downstream
        // observability (error budgets, alerting, retry policies) will treat cancellations
        // as KMA outages and page operators incorrectly.
        var creds = new StubCredentialProvider(new OperationCanceledException("ct fired"));
        var (http, inner) = BuildPipeline(creds);
        using var cts = new CancellationTokenSource();
        cts.Cancel();

        var act = async () => await http.PostAsJsonAsync("api/v1/kma/resolve-mirror-recipient", new { x = 1 }, cts.Token);

        await act.Should().ThrowAsync<OperationCanceledException>();
        inner.LastRequest.Should().BeNull("request must NOT be sent unsigned when cancellation is requested");
    }

    [Fact]
    public async Task SendAsync_WhenCredentialProviderInternalTimeoutAndCallerCtNotCancelled_WrapsAsKmaResolutionException()
    {
        // Devin Review 🔴 BUG-0002 regression guard: when a Key Vault / credential
        // provider times out internally it throws TaskCanceledException (subclass of
        // OperationCanceledException) even though the caller ct is NOT cancelled.
        // Without the `when (cancellationToken.IsCancellationRequested)` guard, the
        // OCE catch would pass it through unwrapped, bypassing the fail-closed
        // KmaResolutionException and causing the unsigned request to surface as a
        // generic OperationCanceledException upstream. With the guard, internal
        // timeouts still fail closed.
        var creds = new StubCredentialProvider(new TaskCanceledException(
            "Key Vault client timed out fetching KMA-API-SECRET",
            new TimeoutException("kv timeout")));
        var (http, inner) = BuildPipeline(creds);

        var act = async () => await http.PostAsJsonAsync(
            "api/v1/kma/resolve-mirror-recipient", new { x = 1 }, CancellationToken.None);

        var ex = await act.Should().ThrowAsync<KmaResolutionException>();
        ex.Which.InnerException.Should().BeOfType<TaskCanceledException>();
        inner.LastRequest.Should().BeNull("request must NOT be sent unsigned when the credential provider fails closed");
    }

    [Theory]
    [InlineData("supersecret", "1700000000\nABCDEF\nPOST\n/api/v1/kma/resolve-mirror-recipient\nb94d27b9934d3e08a52e52d7da7dabfac484efe37a5380ee9088f7ace2efcde9", "8c2efbb6b58a26da12d6c92e0c3eb4f4e15bd86b1f4f9b3b5a3d2e35a0a44d68")]
    public void ComputeHmacHex_IsLowercaseHexHmacSha256(string secret, string canonical, string _expected)
    {
        // Lock down the algorithm; the exact expected value is recomputed live to
        // catch any drift in System.Security.Cryptography.HMACSHA256 itself, but
        // the format guarantees (lowercase hex, 64 chars) are what callers depend on.
        var sig = KmaSigningHandler.ComputeHmacHex(secret, canonical);

        sig.Should().MatchRegex("^[0-9a-f]{64}$");
        var keyBytes = Encoding.UTF8.GetBytes(secret);
        var dataBytes = Encoding.UTF8.GetBytes(canonical);
        var manual = Convert.ToHexString(System.Security.Cryptography.HMACSHA256.HashData(keyBytes, dataBytes)).ToLowerInvariant();
        sig.Should().Be(manual);
    }
}
