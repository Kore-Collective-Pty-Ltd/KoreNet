using System.Net;
using KoreNetMobileApp.Services.Api;
using Xunit;

namespace KoreNetMobileApp.Tests;

public class ApiLayerTests
{
    // ---- Retry policy ----

    [Fact]
    public void MutationWithoutIdempotencyKey_IsNeverRetried()
    {
        Assert.False(ApiRetryPolicy.ShouldRetry(HttpMethod.Post, attempt: 1, hasIdempotencyKey: false));
        Assert.False(ApiRetryPolicy.ShouldRetry(HttpMethod.Put, attempt: 1, hasIdempotencyKey: false));
        Assert.False(ApiRetryPolicy.ShouldRetry(HttpMethod.Delete, attempt: 1, hasIdempotencyKey: false));
    }

    [Fact]
    public void MutationWithIdempotencyKey_MayRetry()
    {
        Assert.True(ApiRetryPolicy.ShouldRetry(HttpMethod.Post, attempt: 1, hasIdempotencyKey: true));
    }

    [Fact]
    public void SafeReads_RetryUpToMaxAttempts()
    {
        Assert.True(ApiRetryPolicy.ShouldRetry(HttpMethod.Get, 1, false));
        Assert.True(ApiRetryPolicy.ShouldRetry(HttpMethod.Get, 2, false));
        Assert.False(ApiRetryPolicy.ShouldRetry(HttpMethod.Get, 3, false));
    }

    [Theory]
    [InlineData(HttpStatusCode.InternalServerError, true)]
    [InlineData(HttpStatusCode.ServiceUnavailable, true)]
    [InlineData(HttpStatusCode.RequestTimeout, true)]
    [InlineData((HttpStatusCode)429, true)]
    [InlineData(HttpStatusCode.BadRequest, false)]
    [InlineData(HttpStatusCode.Unauthorized, false)]
    [InlineData(HttpStatusCode.NotFound, false)]
    public void TransientStatusClassification(HttpStatusCode status, bool expected)
    {
        Assert.Equal(expected, ApiRetryPolicy.IsTransientStatus(status));
    }

    [Fact]
    public void Backoff_GrowsExponentially_AndIsCapped()
    {
        var rng = new Random(42);
        var b1 = ApiRetryPolicy.BackoffForAttempt(1, rng).TotalMilliseconds;
        var b2 = ApiRetryPolicy.BackoffForAttempt(2, rng).TotalMilliseconds;
        var b10 = ApiRetryPolicy.BackoffForAttempt(10, rng).TotalMilliseconds;

        Assert.InRange(b1, 375, 625);       // 500ms ±25%
        Assert.InRange(b2, 750, 1250);      // 1000ms ±25%
        Assert.True(b10 <= 8000);           // capped
    }

    // ---- Idempotency ----

    [Fact]
    public async Task SameScope_AlwaysYieldsSameKey()
    {
        var provider = IdempotencyKeyProvider.InMemory();
        var k1 = await provider.GetOrCreateKeyAsync("payment-create:abc");
        var k2 = await provider.GetOrCreateKeyAsync("payment-create:abc");
        Assert.Equal(k1, k2);
    }

    [Fact]
    public async Task DifferentScopes_YieldDifferentKeys()
    {
        var provider = IdempotencyKeyProvider.InMemory();
        var k1 = await provider.GetOrCreateKeyAsync("payment-create:a");
        var k2 = await provider.GetOrCreateKeyAsync("payment-create:b");
        Assert.NotEqual(k1, k2);
    }

    [Fact]
    public async Task ClearedScope_YieldsNewKey()
    {
        var provider = IdempotencyKeyProvider.InMemory();
        var k1 = await provider.GetOrCreateKeyAsync("payment-create:a");
        await provider.ClearKeyAsync("payment-create:a");
        var k2 = await provider.GetOrCreateKeyAsync("payment-create:a");
        Assert.NotEqual(k1, k2);
    }

    // ---- LICK signing ----

    [Fact]
    public void LickSignature_IsDeterministic()
    {
        var s1 = LickSigner.SignWithKey("payload", "key");
        var s2 = LickSigner.SignWithKey("payload", "key");
        Assert.Equal(s1, s2);
    }

    [Fact]
    public void LickSignature_ChangesWithKey()
    {
        var s1 = LickSigner.SignWithKey("payload", "key-a");
        var s2 = LickSigner.SignWithKey("payload", "key-b");
        Assert.NotEqual(s1, s2);
    }

    [Fact]
    public async Task StampAsync_FailsClosedWithoutKey()
    {
        var signer = new LickSigner(new MissingKeyProvider());
        var request = new HttpRequestMessage(HttpMethod.Post, "https://x.test/payments");
        var stamped = await signer.StampAsync(request, "payload");
        Assert.False(stamped); // must not sign with an empty key
        Assert.False(request.Headers.Contains(LickSigner.SignatureHeader));
    }

    [Fact]
    public async Task StampAsync_SetsAllHeadersWithKey()
    {
        var signer = new LickSigner(new StaticKeyProvider("device-key"));
        var request = new HttpRequestMessage(HttpMethod.Post, "https://x.test/payments");
        Assert.True(await signer.StampAsync(request, "payload"));
        Assert.True(request.Headers.Contains(LickSigner.SignatureHeader));
        Assert.True(request.Headers.Contains(LickSigner.TimestampHeader));
        Assert.True(request.Headers.Contains(LickSigner.NonceHeader));
    }

    // ---- Correlation IDs ----

    [Fact]
    public void CorrelationIds_HaveExpectedFormat_AndAreUnique()
    {
        var provider = new CorrelationIdProvider();
        var a = provider.NewCorrelationId();
        var b = provider.NewCorrelationId();
        Assert.StartsWith("KR-MOB-", a);
        Assert.NotEqual(a, b);
    }

    // ---- Error classification ----

    [Theory]
    [InlineData(HttpStatusCode.Unauthorized, ApiErrorKind.Unauthorized)]
    [InlineData(HttpStatusCode.Forbidden, ApiErrorKind.Forbidden)]
    [InlineData(HttpStatusCode.Conflict, ApiErrorKind.Conflict)]
    [InlineData(HttpStatusCode.InternalServerError, ApiErrorKind.Server)]
    public void StatusClassification(HttpStatusCode status, ApiErrorKind expected)
    {
        Assert.Equal(expected, ApiResult.ClassifyStatus(status));
    }

    [Fact]
    public void IndeterminateError_TellsUserNotToResubmit()
    {
        var error = KoreNetError.Indeterminate("timeout", "KR-MOB-1");
        Assert.Equal("KR-MOB-1", error.ReferenceId);
        Assert.Contains("Do not resubmit", error.UserMessage);
    }

    private sealed class MissingKeyProvider : ILickKeyProvider
    {
        public Task<string?> GetKeyAsync(CancellationToken cancellationToken = default) =>
            Task.FromResult<string?>(null);
    }

    private sealed class StaticKeyProvider : ILickKeyProvider
    {
        private readonly string _key;
        public StaticKeyProvider(string key) => _key = key;
        public Task<string?> GetKeyAsync(CancellationToken cancellationToken = default) =>
            Task.FromResult<string?>(_key);
    }
}
