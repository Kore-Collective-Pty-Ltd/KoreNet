<<<<<<< HEAD
using System.Net.Http.Headers;
using System.Text;
using System.Text.Json;
using System.Security.Cryptography;
using Common.Fabric.Security;

namespace KoreIdBankSettlement.Module.Services;

/// <summary>
/// Raised when a downstream production call cannot be completed at all (transport error,
/// timeout, non-JSON body). This is distinct from a downstream returning a real
/// non-success status (PENDING/REJECTED/UNSUPPORTED), which is surfaced verbatim.
/// </summary>
public sealed class DownstreamCallException : Exception
{
    public int? StatusCode { get; }
    public object? RawResponse { get; }

    public DownstreamCallException(string message, int? statusCode = null, object? rawResponse = null, Exception? inner = null)
        : base(message, inner)
    {
        StatusCode = statusCode;
        RawResponse = rawResponse;
    }
}

/// <summary>Outcome of a downstream call: HTTP status + parsed JSON element (real body).</summary>
public sealed record DownstreamResponse(int StatusCode, JsonElement Body, string RawText)
{
    public bool IsSuccess => StatusCode is >= 200 and < 300;

    public string? GetString(params string[] names)
    {
        if (Body.ValueKind != JsonValueKind.Object) return null;
        foreach (var name in names)
        {
            if (Body.TryGetProperty(name, out var el) && el.ValueKind == JsonValueKind.String)
                return el.GetString();
        }
        return null;
    }

    public bool? GetBool(params string[] names)
    {
        if (Body.ValueKind != JsonValueKind.Object) return null;
        foreach (var name in names)
        {
            if (Body.TryGetProperty(name, out var el) &&
                (el.ValueKind == JsonValueKind.True || el.ValueKind == JsonValueKind.False))
                return el.GetBoolean();
        }
        return null;
    }

    /// <summary>The raw body as a JSON-serialisable object for safe echo to the operator.</summary>
    public object RawObject()
    {
        try { return JsonSerializer.Deserialize<object>(RawText) ?? RawText; }
        catch { return RawText; }
    }
}

/// <summary>
/// Shared fail-closed HTTP client for downstream production services. Attaches the
/// downstream bearer credential and correlation id, enforces a timeout, and returns the
/// real status + body. Never invents a response.
/// </summary>
public sealed class DownstreamHttpClient
{
    private readonly HttpClient _http;
    private readonly string _authSecret;
    private readonly int _timeoutMs;
    private readonly ILickSigner _lickSigner;

    public DownstreamHttpClient(HttpClient http, string authSecret, int timeoutMs, ILickSigner lickSigner)
    {
        _http = http;
        _authSecret = authSecret;
        _timeoutMs = timeoutMs;
        _lickSigner = lickSigner;
    }

    public Task<DownstreamResponse> PostAsync(Uri baseUrl, string path, object payload, string correlationId, CancellationToken ct)
        => SendAsync(HttpMethod.Post, baseUrl, path, payload, correlationId, ct);

    public Task<DownstreamResponse> GetAsync(Uri baseUrl, string path, string correlationId, CancellationToken ct)
        => SendAsync(HttpMethod.Get, baseUrl, path, null, correlationId, ct);

    public Task<DownstreamResponse> PostHmacAsync(
        Uri baseUrl, string path, object payload, string correlationId, string hmacSecret, CancellationToken ct)
    {
        var body = JsonSerializer.Serialize(payload);
        var signature = Convert.ToHexStringLower(
            HMACSHA256.HashData(Encoding.UTF8.GetBytes(hmacSecret), Encoding.UTF8.GetBytes(body)));
        return SendAsync(HttpMethod.Post, baseUrl, path, payload, correlationId, ct, signature);
    }

    private async Task<DownstreamResponse> SendAsync(
        HttpMethod method, Uri baseUrl, string path, object? payload, string correlationId, CancellationToken ct,
        string? bankFacingSignature = null)
    {
        var url = new Uri(baseUrl, path);
        using var request = new HttpRequestMessage(method, url);
        var requestBody = payload is null ? string.Empty : JsonSerializer.Serialize(payload);
        var lickTimestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
        request.Headers.Authorization = new AuthenticationHeaderValue("Bearer", _authSecret);
        request.Headers.TryAddWithoutValidation("X-Correlation-Id", correlationId);
        request.Headers.TryAddWithoutValidation("x-lick-ts", lickTimestamp.ToString());
        request.Headers.TryAddWithoutValidation("x-lick-sig", _lickSigner.Sign(requestBody, lickTimestamp));
        request.Headers.TryAddWithoutValidation("x-lick-variant", "settlement");
        if (!string.IsNullOrWhiteSpace(bankFacingSignature))
            request.Headers.TryAddWithoutValidation("X-Kore-Signature", bankFacingSignature);
        request.Headers.Accept.Add(new MediaTypeWithQualityHeaderValue("application/json"));

        if (payload is not null)
        {
            request.Content = new StringContent(requestBody, Encoding.UTF8, "application/json");
        }

        using var timeoutCts = CancellationTokenSource.CreateLinkedTokenSource(ct);
        timeoutCts.CancelAfter(_timeoutMs);

        HttpResponseMessage response;
        string text;
        try
        {
            response = await _http.SendAsync(request, HttpCompletionOption.ResponseContentRead, timeoutCts.Token);
            text = await response.Content.ReadAsStringAsync(timeoutCts.Token);
        }
        catch (OperationCanceledException) when (!ct.IsCancellationRequested)
        {
            throw new DownstreamCallException($"Downstream timeout after {_timeoutMs}ms calling {url}.");
        }
        catch (HttpRequestException ex)
        {
            throw new DownstreamCallException($"Downstream transport error calling {url}: {ex.Message}", inner: ex);
        }

        JsonElement body = default;
        if (!string.IsNullOrWhiteSpace(text))
        {
            try
            {
                using var doc = JsonDocument.Parse(text);
                body = doc.RootElement.Clone();
            }
            catch (JsonException)
            {
                // Non-JSON body from a production service is a hard failure — do not guess.
                throw new DownstreamCallException(
                    $"Downstream {url} returned status {(int)response.StatusCode} with a non-JSON body.",
                    (int)response.StatusCode, text);
            }
        }

        return new DownstreamResponse((int)response.StatusCode, body, text);
    }
}
=======
using System.Net.Http.Headers;
using System.Text;
using System.Text.Json;
using System.Security.Cryptography;
using Common.Fabric.Security;

namespace KoreIdBankSettlement.Module.Services;

/// <summary>
/// Raised when a downstream production call cannot be completed at all (transport error,
/// timeout, non-JSON body). This is distinct from a downstream returning a real
/// non-success status (PENDING/REJECTED/UNSUPPORTED), which is surfaced verbatim.
/// </summary>
public sealed class DownstreamCallException : Exception
{
    public int? StatusCode { get; }
    public object? RawResponse { get; }

    public DownstreamCallException(string message, int? statusCode = null, object? rawResponse = null, Exception? inner = null)
        : base(message, inner)
    {
        StatusCode = statusCode;
        RawResponse = rawResponse;
    }
}

/// <summary>Outcome of a downstream call: HTTP status + parsed JSON element (real body).</summary>
public sealed record DownstreamResponse(int StatusCode, JsonElement Body, string RawText)
{
    public bool IsSuccess => StatusCode is >= 200 and < 300;

    public string? GetString(params string[] names)
    {
        if (Body.ValueKind != JsonValueKind.Object) return null;
        foreach (var name in names)
        {
            if (Body.TryGetProperty(name, out var el) && el.ValueKind == JsonValueKind.String)
                return el.GetString();
        }
        return null;
    }

    public bool? GetBool(params string[] names)
    {
        if (Body.ValueKind != JsonValueKind.Object) return null;
        foreach (var name in names)
        {
            if (Body.TryGetProperty(name, out var el) &&
                (el.ValueKind == JsonValueKind.True || el.ValueKind == JsonValueKind.False))
                return el.GetBoolean();
        }
        return null;
    }

    /// <summary>The raw body as a JSON-serialisable object for safe echo to the operator.</summary>
    public object RawObject()
    {
        try { return JsonSerializer.Deserialize<object>(RawText) ?? RawText; }
        catch { return RawText; }
    }
}

/// <summary>
/// Shared fail-closed HTTP client for downstream production services. Attaches the
/// downstream bearer credential and correlation id, enforces a timeout, and returns the
/// real status + body. Never invents a response.
/// </summary>
public sealed class DownstreamHttpClient
{
    private readonly HttpClient _http;
    private readonly string _authSecret;
    private readonly int _timeoutMs;
    private readonly ILickSigner _lickSigner;

    public DownstreamHttpClient(HttpClient http, string authSecret, int timeoutMs, ILickSigner lickSigner)
    {
        _http = http;
        _authSecret = authSecret;
        _timeoutMs = timeoutMs;
        _lickSigner = lickSigner;
    }

    public Task<DownstreamResponse> PostAsync(Uri baseUrl, string path, object payload, string correlationId, CancellationToken ct)
        => SendAsync(HttpMethod.Post, baseUrl, path, payload, correlationId, ct);

    public Task<DownstreamResponse> GetAsync(Uri baseUrl, string path, string correlationId, CancellationToken ct)
        => SendAsync(HttpMethod.Get, baseUrl, path, null, correlationId, ct);

    public Task<DownstreamResponse> PostHmacAsync(
        Uri baseUrl, string path, object payload, string correlationId, string hmacSecret, CancellationToken ct)
    {
        var body = JsonSerializer.Serialize(payload);
        var signature = Convert.ToHexStringLower(
            HMACSHA256.HashData(Encoding.UTF8.GetBytes(hmacSecret), Encoding.UTF8.GetBytes(body)));
        return SendAsync(HttpMethod.Post, baseUrl, path, payload, correlationId, ct, signature);
    }

    private async Task<DownstreamResponse> SendAsync(
        HttpMethod method, Uri baseUrl, string path, object? payload, string correlationId, CancellationToken ct,
        string? bankFacingSignature = null)
    {
        var url = new Uri(baseUrl, path);
        using var request = new HttpRequestMessage(method, url);
        var requestBody = payload is null ? string.Empty : JsonSerializer.Serialize(payload);
        var lickTimestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
        request.Headers.Authorization = new AuthenticationHeaderValue("Bearer", _authSecret);
        request.Headers.TryAddWithoutValidation("X-Correlation-Id", correlationId);
        request.Headers.TryAddWithoutValidation("x-lick-ts", lickTimestamp.ToString());
        request.Headers.TryAddWithoutValidation("x-lick-sig", _lickSigner.Sign(requestBody, lickTimestamp));
        request.Headers.TryAddWithoutValidation("x-lick-variant", "settlement");
        if (!string.IsNullOrWhiteSpace(bankFacingSignature))
            request.Headers.TryAddWithoutValidation("X-Kore-Signature", bankFacingSignature);
        request.Headers.Accept.Add(new MediaTypeWithQualityHeaderValue("application/json"));

        if (payload is not null)
        {
            request.Content = new StringContent(requestBody, Encoding.UTF8, "application/json");
        }

        using var timeoutCts = CancellationTokenSource.CreateLinkedTokenSource(ct);
        timeoutCts.CancelAfter(_timeoutMs);

        HttpResponseMessage response;
        string text;
        try
        {
            response = await _http.SendAsync(request, HttpCompletionOption.ResponseContentRead, timeoutCts.Token);
            text = await response.Content.ReadAsStringAsync(timeoutCts.Token);
        }
        catch (OperationCanceledException) when (!ct.IsCancellationRequested)
        {
            throw new DownstreamCallException($"Downstream timeout after {_timeoutMs}ms calling {url}.");
        }
        catch (HttpRequestException ex)
        {
            throw new DownstreamCallException($"Downstream transport error calling {url}: {ex.Message}", inner: ex);
        }

        JsonElement body = default;
        if (!string.IsNullOrWhiteSpace(text))
        {
            try
            {
                using var doc = JsonDocument.Parse(text);
                body = doc.RootElement.Clone();
            }
            catch (JsonException)
            {
                // Non-JSON body from a production service is a hard failure — do not guess.
                throw new DownstreamCallException(
                    $"Downstream {url} returned status {(int)response.StatusCode} with a non-JSON body.",
                    (int)response.StatusCode, text);
            }
        }

        return new DownstreamResponse((int)response.StatusCode, body, text);
    }
}
>>>>>>> origin/main
