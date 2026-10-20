using System.Net;

namespace KoreNetMobileApp.Services.Api;

/// <summary>
/// Retry policy for KoreNet API calls.
///
/// Hard rule: mutating financial instructions (POST/PUT/DELETE without an
/// idempotency guarantee the backend has confirmed) are never retried
/// automatically — an ambiguous failure becomes Indeterminate, not a resend.
/// Retries apply only to safe (idempotent) reads, on transient conditions.
/// </summary>
public static class ApiRetryPolicy
{
    public const int MaxReadAttempts = 3;

    /// <summary>HTTP methods that are safe to retry by HTTP semantics.</summary>
    public static bool IsSafeMethod(HttpMethod method) =>
        method == HttpMethod.Get || method == HttpMethod.Head || method == HttpMethod.Options;

    /// <summary>
    /// Whether a response status is a transient failure worth retrying.
    /// 408, 429 and 5xx are transient. 4xx (other than 408/429) are not.
    /// </summary>
    public static bool IsTransientStatus(HttpStatusCode status) =>
        status == HttpStatusCode.RequestTimeout
        || status == (HttpStatusCode)429
        || (int)status >= 500;

    /// <summary>
    /// Whether this attempt may be retried.
    /// </summary>
    /// <param name="method">Request method.</param>
    /// <param name="attempt">1-based attempt number just completed.</param>
    /// <param name="hasIdempotencyKey">
    /// True when the request carries an idempotency key that the backend
    /// honours — only then may a mutating request be retried automatically.
    /// </param>
    public static bool ShouldRetry(HttpMethod method, int attempt, bool hasIdempotencyKey)
    {
        if (attempt >= MaxReadAttempts) return false;
        return IsSafeMethod(method) || hasIdempotencyKey;
    }

    /// <summary>
    /// Exponential backoff with jitter: base 500ms, doubling per attempt,
    /// capped at 8s, ±25% jitter. Pure and deterministic under a seeded RNG
    /// for tests; callers pass Random.Shared.
    /// </summary>
    public static TimeSpan BackoffForAttempt(int attempt, Random? rng = null)
    {
        if (attempt < 1) attempt = 1;
        var baseMs = 500.0 * Math.Pow(2, attempt - 1);
        var capped = Math.Min(baseMs, 8000);
        var jitter = (rng ?? Random.Shared).NextDouble() * 0.5 + 0.75; // 0.75–1.25
        return TimeSpan.FromMilliseconds(capped * jitter);
    }
}
