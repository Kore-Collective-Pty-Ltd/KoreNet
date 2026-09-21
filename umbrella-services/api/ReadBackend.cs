using System.Net;
using System.Net.Http.Headers;
using System.Text.Json;
using Microsoft.AspNetCore.Http;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace UmbrellaApi;

public sealed class ReadBackend(HttpClient client, IConfiguration configuration, ILogger<ReadBackend> logger, IFailureAudit audit)
{
    public Task<IResult> ApprovalQueue(HttpContext context)
    {
        var supplied = context.Request.Query["limit"];
        if (context.Request.Query.Keys.Any(key => key != "limit") || supplied.Count > 1 ||
            (supplied.Count == 1 && (!int.TryParse(supplied[0], out var parsed) || parsed < 1 || parsed > 100)))
            return Task.FromResult(Failure(context, 400, "INVALID_LIMIT"));
        var limit = supplied.Count == 0 ? 100 : int.Parse(supplied[0]!);
        return Forward(context, $"/api/v1/approvals/queue?limit={limit}", true);
    }

    public Task<IResult> EvidenceJob(HttpContext context, string jobId)
    {
        if (context.Request.Query.Count != 0 || jobId.Length is < 1 or > 128 ||
            jobId.Any(character => !char.IsAsciiLetterOrDigit(character) && character != '-' && character != '_'))
            return Task.FromResult(Failure(context, 400, "INVALID_JOB_ID"));
        return Forward(context, "/api/v1/ops/evidence/jobs/" + jobId, false);
    }

    private async Task<IResult> Forward(HttpContext context, string path, bool expectArray)
    {
        var authorization = context.Request.Headers.Authorization;
        if (authorization.Count != 1 || !AuthenticationHeaderValue.TryParse(authorization[0], out var bearer) ||
            !string.Equals(bearer.Scheme, "Bearer", StringComparison.OrdinalIgnoreCase) || string.IsNullOrWhiteSpace(bearer.Parameter))
            return Failure(context, 401, "BEARER_REQUIRED");
        if (!Uri.TryCreate(configuration["UMBRELLA_READ_API_URL"], UriKind.Absolute, out var upstream) ||
            upstream.Scheme != "https" || !string.IsNullOrEmpty(upstream.UserInfo) ||
            upstream.AbsolutePath != "/" || upstream.Query.Length != 0 || upstream.Fragment.Length != 0)
            return Failure(context, 503, "READ_BACKEND_NOT_CONFIGURED");

        using var request = new HttpRequestMessage(HttpMethod.Get, new Uri(upstream, path));
        request.Headers.Authorization = bearer;
        request.Headers.Accept.Add(new MediaTypeWithQualityHeaderValue("application/json"));
        request.Headers.Add("X-Correlation-ID", context.TraceIdentifier);
        foreach (var header in new[] { "X-Tenant-Id", "X-Tenant-Slug" })
        {
            if (!context.Request.Headers.TryGetValue(header, out var value)) continue;
            if (value.Count != 1 || value[0]!.Length > 128 || value[0]!.Any(char.IsControl))
                return Failure(context, 400, "INVALID_TENANT_HEADER");
            request.Headers.Add(header, value[0]);
        }

        try
        {
            using var deadline = CancellationTokenSource.CreateLinkedTokenSource(context.RequestAborted);
            deadline.CancelAfter(TimeSpan.FromSeconds(15));
            using var response = await client.SendAsync(request, HttpCompletionOption.ResponseHeadersRead, deadline.Token);
            if (response.StatusCode is HttpStatusCode.Unauthorized or HttpStatusCode.Forbidden or HttpStatusCode.NotFound or HttpStatusCode.TooManyRequests)
                return Failure(context, (int)response.StatusCode, "UPSTREAM_REQUEST_REJECTED");
            if (!response.IsSuccessStatusCode || response.Content.Headers.ContentType?.MediaType != "application/json")
                throw new InvalidDataException("Unexpected upstream response");
            await response.Content.LoadIntoBufferAsync(2 * 1024 * 1024, deadline.Token);
            var payload = await response.Content.ReadAsByteArrayAsync(deadline.Token);
            using var document = JsonDocument.Parse(payload);
            if (document.RootElement.ValueKind != (expectArray ? JsonValueKind.Array : JsonValueKind.Object))
                throw new InvalidDataException("Unexpected upstream JSON shape");
            context.Response.Headers.CacheControl = "no-store";
            context.Response.Headers["X-Correlation-ID"] = context.TraceIdentifier;
            return Results.Bytes(payload, "application/json; charset=utf-8");
        }
        catch (OperationCanceledException) when (context.RequestAborted.IsCancellationRequested) { throw; }
        catch (Exception error) when (error is HttpRequestException or OperationCanceledException or JsonException or InvalidDataException)
        {
            logger.LogError("eventType={EventType} source={Source} correlationId={CorrelationId} severity={Severity} timestampUtc={TimestampUtc} errorType={ErrorType}",
                "umbrella.read.failed", "umbrella-api", context.TraceIdentifier, "HIGH", DateTimeOffset.UtcNow, error.GetType().Name);
            var delivery = await audit.RecordAsync(context.TraceIdentifier, error.GetType().Name);
            context.Response.Headers["X-Audit-Delivery"] = delivery;
            return Failure(context, 502, "READ_BACKEND_FAILED");
        }
    }

    public static IResult Failure(HttpContext context, int status, string code)
    {
        context.Response.Headers.CacheControl = "no-store";
        context.Response.Headers["X-Correlation-ID"] = context.TraceIdentifier;
        return Results.Json(new { service = "umbrella-api", status = code, correlationId = context.TraceIdentifier,
            executionPerformed = false }, statusCode: status);
    }
}