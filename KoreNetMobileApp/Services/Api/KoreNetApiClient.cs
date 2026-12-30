using System.Net;
using System.Net.Http.Headers;
using System.Net.Http.Json;
using System.Text.Json;
using KoreNetMobileApp.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreNetMobileApp.Services.Api;

/// <summary>
/// Typed API client for all KoreNet backend calls. Single choke point for:
/// bearer auth with single-flight refresh on 401, correlation IDs on every
/// request, idempotency keys on mutations, LICK signing where required,
/// read-only retry with exponential backoff, and uniform error classification.
///
/// Invariant: mutating calls are never auto-retried without a backend-honoured
/// idempotency key; ambiguous outcomes surface as Indeterminate, never as a
/// fabricated state.
/// </summary>
public sealed class KoreNetApiClient
{
    public const string CorrelationHeader = "X-Correlation-ID";
    public const string TraceHeader = "x-sentinel-trace";
    public const string IdempotencyHeader = "Idempotency-Key";
    public const string ActingEntityHeader = "X-Acting-Entity";

    private readonly HttpClient _httpClient;
    private readonly IAuthenticationService _authService;
    private readonly MobileEnvironmentConfig _config;
    private readonly ICorrelationIdProvider _correlationIds;
    private readonly LickSigner _lickSigner;
    private readonly IIdempotencyKeyProvider _idempotencyKeys;
    private readonly IActingEntityService? _actingEntity;
    private readonly ILogger<KoreNetApiClient>? _logger;
    private readonly JsonSerializerOptions _json = new() { PropertyNameCaseInsensitive = true };
    private readonly SemaphoreSlim _refreshLock = new(1, 1);

    public KoreNetApiClient(
        HttpClient httpClient,
        IAuthenticationService authService,
        MobileEnvironmentConfig config,
        ICorrelationIdProvider correlationIds,
        LickSigner lickSigner,
        IIdempotencyKeyProvider idempotencyKeys,
        ILogger<KoreNetApiClient>? logger = null,
        IActingEntityService? actingEntity = null)
    {
        _httpClient = httpClient;
        _authService = authService;
        _config = config;
        _correlationIds = correlationIds;
        _lickSigner = lickSigner;
        _idempotencyKeys = idempotencyKeys;
        _actingEntity = actingEntity;
        _logger = logger;
    }

    public string CorrelationId { get; private set; } = string.Empty;

    public Task<ApiResult<T>> GetAsync<T>(string path, CancellationToken cancellationToken = default) =>
        SendAsync<T>(HttpMethod.Get, path, body: null, idempotencyScope: null,
            requireLick: false, cancellationToken);

    /// <summary>Binary GET for server-issued documents (PDFs, statements, evidence).</summary>
    public Task<ApiResult<byte[]>> GetBytesAsync(string path, CancellationToken cancellationToken = default) =>
        SendBytesAsync(path, cancellationToken);

    private async Task<ApiResult<byte[]>> SendBytesAsync(string path, CancellationToken cancellationToken)
    {
        var correlationId = _correlationIds.NewCorrelationId();
        CorrelationId = correlationId;
        var originalEntity = _actingEntity?.CurrentEntityId;
        var url = ResolveUrl(path);
        var refreshed = false;
        var attempt = 0;

        while (true)
        {
            attempt++;
            using var request = new HttpRequestMessage(HttpMethod.Get, url);
            request.Headers.TryAddWithoutValidation(CorrelationHeader, correlationId);
            request.Headers.TryAddWithoutValidation(TraceHeader, correlationId);
            if (originalEntity is { } actingEntity)
                request.Headers.TryAddWithoutValidation(ActingEntityHeader, actingEntity);
            var token = await _authService.GetTokenAsync();
            if (!string.IsNullOrEmpty(token))
                request.Headers.Authorization = new AuthenticationHeaderValue("Bearer", token);

            if (!OrganisationScope.Matches(originalEntity, _actingEntity?.CurrentEntityId))
                return ApiResult<byte[]>.Fail(OrganisationChanged(correlationId));

            HttpResponseMessage? response;
            try
            {
                response = await _httpClient.SendAsync(request, cancellationToken);
            }
            catch (HttpRequestException ex)
            {
                if (ApiRetryPolicy.ShouldRetry(HttpMethod.Get, attempt, false))
                {
                    await Delay(attempt, cancellationToken);
                    continue;
                }
                return ApiResult<byte[]>.Fail(KoreNetError.Network(ex.Message, correlationId));
            }
            catch (Exception ex)
            {
                return ApiResult<byte[]>.Fail(KoreNetError.Network(ex.Message, correlationId));
            }

            using (response)
            {
                if (response.StatusCode == HttpStatusCode.Unauthorized && !refreshed)
                {
                    refreshed = true;
                    if (await RefreshSingleFlightAsync(cancellationToken)) continue;
                }
                else if (response.IsSuccessStatusCode)
                {
                    return ApiResult<byte[]>.Ok(await response.Content.ReadAsByteArrayAsync(cancellationToken));
                }
                else if (ApiRetryPolicy.IsTransientStatus(response.StatusCode)
                         && ApiRetryPolicy.ShouldRetry(HttpMethod.Get, attempt, false))
                {
                    await Delay(attempt, cancellationToken);
                    continue;
                }

                var kind = ApiResult.ClassifyStatus(response.StatusCode);
                return ApiResult<byte[]>.Fail(new KoreNetError(kind,
                    $"HTTP {(int)response.StatusCode} downloading {path}",
                    ApiResult.DefaultUserMessage(kind), response.StatusCode, correlationId));
            }
        }
    }

    /// <summary>
    /// Mutating call. <paramref name="idempotencyScope"/> is mandatory — it is
    /// the caller-scoped identity of this logical operation (e.g.
    /// "payment-create:&lt;draftId&gt;"). The same scope always yields the same
    /// Idempotency-Key, so retries and double-taps collapse server-side.
    /// </summary>
    public Task<ApiResult<T>> PostAsync<T>(string path, object? body, string idempotencyScope,
        bool requireLick = true, CancellationToken cancellationToken = default) =>
        SendAsync<T>(HttpMethod.Post, path, body, idempotencyScope, requireLick, cancellationToken);

    public Task<ApiResult<T>> PutAsync<T>(string path, object? body, string idempotencyScope,
        bool requireLick = true, CancellationToken cancellationToken = default) =>
        SendAsync<T>(HttpMethod.Put, path, body, idempotencyScope, requireLick, cancellationToken);

    private async Task<ApiResult<T>> SendAsync<T>(HttpMethod method, string path, object? body,
        string? idempotencyScope, bool requireLick, CancellationToken cancellationToken)
    {
        var correlationId = _correlationIds.NewCorrelationId();
        CorrelationId = correlationId;
        var isMutation = !ApiRetryPolicy.IsSafeMethod(method);
        // Snapshot before any await, including creation of the idempotency key.
        var originalEntity = _actingEntity?.CurrentEntityId;
        var url = ResolveUrl(path);
        var discovery = string.Equals(new Uri(url).AbsolutePath,
            "/api/v1/organisations", StringComparison.OrdinalIgnoreCase);

        string? idempotencyKey = null;
        if (isMutation)
        {
            if (string.IsNullOrWhiteSpace(idempotencyScope))
            {
                // Fail closed: a mutation without a scope cannot be made idempotent.
                return ApiResult<T>.Fail(new KoreNetError(ApiErrorKind.Validation,
                    $"Mutation to {path} attempted without an idempotency scope.",
                    "Internal error: the operation could not be made safe. It was not sent.",
                    null, correlationId));
            }
            idempotencyKey = await _idempotencyKeys.GetOrCreateKeyAsync(idempotencyScope, cancellationToken);
        }

        var attempt = 0;
        var refreshed = false;

        while (true)
        {
            attempt++;
            using var request = new HttpRequestMessage(method, url);
            request.Headers.TryAddWithoutValidation(CorrelationHeader, correlationId);
            request.Headers.TryAddWithoutValidation(TraceHeader, correlationId);
            if (idempotencyKey is not null)
                request.Headers.TryAddWithoutValidation(IdempotencyHeader, idempotencyKey);
            if (!discovery && originalEntity is { } actingEntity)
                request.Headers.TryAddWithoutValidation(ActingEntityHeader, actingEntity);

            var token = await _authService.GetTokenAsync();
            if (!string.IsNullOrEmpty(token))
                request.Headers.Authorization = new AuthenticationHeaderValue("Bearer", token);

            if (requireLick)
            {
                // Canonical sign path: the request URI path minus the
                // /api/v1 prefix — identical to the upstream normalization,
                // and stable whether the caller passed a relative path or an
                // absolute identity-host URL.
                var signPath = request.RequestUri?.AbsolutePath.TrimStart('/') ?? path;
                if (signPath.StartsWith("api/v1/", StringComparison.OrdinalIgnoreCase))
                    signPath = signPath["api/v1/".Length..];
                var stamped = await _lickSigner.StampAsync(
                    request, $"{method.Method}:{signPath}:{correlationId}", cancellationToken);
                if (!stamped)
                {
                    if (_config.RequireLickSignature)
                    {
                        return ApiResult<T>.Fail(new KoreNetError(ApiErrorKind.Validation,
                            "LICK signing key not provisioned; signed request not sent.",
                            "This device is not enrolled for signed operations. Re-enrol or contact support.",
                            null, correlationId));
                    }
                    _logger?.LogWarning("LICK key absent; sending unsigned in {Environment} (allowed by policy)",
                        _config.Environment);
                }
            }

            if (body is not null)
                request.Content = JsonContent.Create(body, options: _json);

            if (!discovery && !OrganisationScope.Matches(originalEntity, _actingEntity?.CurrentEntityId))
                return ApiResult<T>.Fail(isMutation && attempt > 1
                    ? KoreNetError.Indeterminate("Organisation changed after submission", correlationId)
                    : OrganisationChanged(correlationId));

            HttpResponseMessage? response = null;
            try
            {
                response = await _httpClient.SendAsync(request, cancellationToken);
            }
            catch (OperationCanceledException) when (!cancellationToken.IsCancellationRequested)
            {
                if (isMutation)
                    return ApiResult<T>.Fail(KoreNetError.Indeterminate($"Timeout after submitting {method} {path}", correlationId));
                if (Retry(method, attempt, idempotencyKey)) { await Delay(attempt, cancellationToken); continue; }
                return ApiResult<T>.Fail(KoreNetError.Timeout($"Timeout calling {method} {path}", correlationId));
            }
            catch (HttpRequestException ex)
            {
                _logger?.LogWarning(ex, "Network error calling {Method} {Path} ({CorrelationId})", method, path, correlationId);
                if (isMutation)
                    return ApiResult<T>.Fail(KoreNetError.Indeterminate($"{ex.Message} after submitting {method} {path}", correlationId));
                if (Retry(method, attempt, idempotencyKey)) { await Delay(attempt, cancellationToken); continue; }
                return ApiResult<T>.Fail(KoreNetError.Network(ex.Message, correlationId));
            }

            if (response.StatusCode == HttpStatusCode.Unauthorized && !refreshed)
            {
                refreshed = true;
                response.Dispose();
                if (await RefreshSingleFlightAsync(cancellationToken)) continue;
                return ApiResult<T>.Fail(new KoreNetError(ApiErrorKind.Unauthorized,
                    "Token refresh failed", ApiResult.DefaultUserMessage(ApiErrorKind.Unauthorized),
                    HttpStatusCode.Unauthorized, correlationId));
            }

            if (!response.IsSuccessStatusCode)
            {
                if (ApiRetryPolicy.IsTransientStatus(response.StatusCode)
                    && Retry(method, attempt, idempotencyKey))
                {
                    var retryStatus = response.StatusCode;
                    response.Dispose();
                    await Delay(attempt, cancellationToken);
                    _logger?.LogInformation("Retrying {Method} {Path} after {Status} (attempt {Attempt})",
                        method, path, retryStatus, attempt);
                    continue;
                }

                var statusCode = response.StatusCode;
                var kind = ApiResult.ClassifyStatus(statusCode);
                var detail = await SafeReadAsync(response, cancellationToken);
                response.Dispose();
                return ApiResult<T>.Fail(new KoreNetError(kind,
                    $"HTTP {(int)statusCode} {detail}",
                    ApiResult.DefaultUserMessage(kind) + $" Reference: {correlationId}", statusCode, correlationId));
            }

            try
            {
                var data = await response.Content.ReadFromJsonAsync<T>(_json, cancellationToken);
                return ApiResult<T>.Ok(data!);
            }
            catch (JsonException ex)
            {
                _logger?.LogWarning(ex, "Schema parse failure for {Method} {Path}", method, path);
                return ApiResult<T>.Fail(new KoreNetError(ApiErrorKind.Server,
                    $"Unparseable response: {ex.Message}",
                    "Received an unexpected response from KoreNet services. Reference: " + correlationId,
                    response.StatusCode, correlationId));
            }
            finally
            {
                response.Dispose();
            }
        }

        bool Retry(HttpMethod m, int a, string? idemKey) =>
            ApiRetryPolicy.ShouldRetry(m, a, hasIdempotencyKey: idemKey is not null);
    }

    /// <summary>
    /// Resolves a request path to a URL. Relative paths are bound to the
    /// configured API base; absolute URLs (e.g. the Sentinel/tenant-portal
    /// host) pass through unchanged so they share the same auth, correlation,
    /// idempotency and LICK pipeline.
    /// </summary>
    private string ResolveUrl(string path) =>
        path.StartsWith("http://", StringComparison.OrdinalIgnoreCase)
        || path.StartsWith("https://", StringComparison.OrdinalIgnoreCase)
            ? path
            : $"{_config.ApiBaseUrl.TrimEnd('/')}/{path.TrimStart('/')}";

    private static KoreNetError OrganisationChanged(string reference) =>
        new(ApiErrorKind.Conflict, "Organisation changed", "Organisation changed. Refresh before continuing.",
            ReferenceId: reference);

    private async Task<bool> RefreshSingleFlightAsync(CancellationToken cancellationToken)
    {
        await _refreshLock.WaitAsync(cancellationToken);
        try
        {
            return await _authService.RefreshTokenAsync();
        }
        finally
        {
            _refreshLock.Release();
        }
    }

    private static async Task Delay(int attempt, CancellationToken cancellationToken)
    {
        try { await Task.Delay(ApiRetryPolicy.BackoffForAttempt(attempt), cancellationToken); }
        catch (OperationCanceledException) { }
    }

    private static async Task<string> SafeReadAsync(HttpResponseMessage response, CancellationToken cancellationToken)
    {
        try
        {
            var body = await response.Content.ReadAsStringAsync(cancellationToken);
            return body.Length > 300 ? body[..300] : body;
        }
        catch { return string.Empty; }
    }
}
