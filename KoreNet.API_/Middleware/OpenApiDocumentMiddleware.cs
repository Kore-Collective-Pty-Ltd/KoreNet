using System.Text.Json;
using System.Text.Json.Nodes;
using KoreNet.API.Messaging;

namespace KoreNet.API.Middleware;

public sealed class OpenApiDocumentMiddleware(
    RequestDelegate next,
    string upstream,
    ILogger<OpenApiDocumentMiddleware> logger)
{
    public async Task InvokeAsync(HttpContext context, IHttpClientFactory clients, IEventPublisher events)
    {
        if (!HttpMethods.IsGet(context.Request.Method) ||
            !string.Equals(context.Request.Path.Value, "/openapi.json", StringComparison.OrdinalIgnoreCase))
        {
            await next(context);
            return;
        }

        string payload;
        try
        {
            using var deadline = CancellationTokenSource.CreateLinkedTokenSource(context.RequestAborted);
            deadline.CancelAfter(TimeSpan.FromSeconds(30));
            using var response = await clients.CreateClient().GetAsync(
                new Uri(new Uri(upstream), "/openapi.json"), deadline.Token);
            response.EnsureSuccessStatusCode();
            payload = await response.Content.ReadAsStringAsync(deadline.Token);
            var document = JsonNode.Parse(payload) as JsonObject;
            if (document?["openapi"] is not JsonValue version ||
                !version.TryGetValue<string>(out var versionText) ||
                !versionText.StartsWith("3.", StringComparison.Ordinal) ||
                document["info"] is not JsonObject info ||
                info["title"] is not JsonValue title || !title.TryGetValue<string>(out var titleText) || string.IsNullOrWhiteSpace(titleText) ||
                info["version"] is not JsonValue apiVersion || !apiVersion.TryGetValue<string>(out var apiVersionText) || string.IsNullOrWhiteSpace(apiVersionText) ||
                document["paths"] is not JsonObject)
            {
                throw new JsonException("Upstream response is not an OpenAPI document");
            }
        }
        catch (OperationCanceledException) when (context.RequestAborted.IsCancellationRequested)
        {
            throw;
        }
        catch (Exception error) when (error is HttpRequestException or JsonException or OperationCanceledException or InvalidOperationException)
        {
            logger.LogError("OpenAPI retrieval failed. source={Source} correlationId={CorrelationId} severity={Severity} timestamp={Timestamp} errorType={ErrorType}",
                nameof(OpenApiDocumentMiddleware), context.TraceIdentifier, "HIGH", DateTimeOffset.UtcNow, error.GetType().Name);
            await events.PublishAsync("korenet-infrastructure-errors", new
            {
                eventType = "openapi.retrieval.failed",
                source = nameof(OpenApiDocumentMiddleware),
                correlationId = context.TraceIdentifier,
                causationId = context.TraceIdentifier,
                severity = "HIGH",
                timestampUtc = DateTimeOffset.UtcNow,
                errorType = error.GetType().Name
            }, context.RequestAborted);
            context.Response.StatusCode = StatusCodes.Status502BadGateway;
            await context.Response.WriteAsJsonAsync(new
            {
                error = "OpenAPI upstream unavailable or invalid",
                correlationId = context.TraceIdentifier
            }, context.RequestAborted);
            return;
        }

        context.Response.StatusCode = StatusCodes.Status200OK;
        context.Response.ContentType = "application/json; charset=utf-8";
        context.Response.Headers.CacheControl = "no-store";
        await context.Response.WriteAsync(payload, context.RequestAborted);
    }
}