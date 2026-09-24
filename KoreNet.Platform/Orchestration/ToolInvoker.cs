using System.Diagnostics;
using System.Net.Http.Json;
using System.Text.Json.Nodes;
using Microsoft.Extensions.Logging;
using KoreNet.Platform.Contracts;

namespace KoreNet.Platform.Orchestration;

/// <summary>
/// Invokes a tool's unified execute endpoint. The platform (not the tool) owns invocation,
/// correlation propagation, and timeout enforcement.
/// </summary>
public interface IToolInvoker
{
    Task<ToolExecutionResult> InvokeAsync(ToolDescriptor tool, ToolExecutionRequest request, CancellationToken cancellationToken = default);
}

/// <summary>
/// HTTP tool invoker. Calls <c>POST {endpoint}</c> with the unified request body and
/// propagates the correlation standard via headers. Enforces the tool's declared timeout.
/// </summary>
public sealed class HttpToolInvoker : IToolInvoker
{
    private readonly IHttpClientFactory _httpClientFactory;
    private readonly ILogger<HttpToolInvoker> _logger;

    public const string HttpClientName = "korenet-platform-tools";

    public HttpToolInvoker(IHttpClientFactory httpClientFactory, ILogger<HttpToolInvoker> logger)
    {
        _httpClientFactory = httpClientFactory;
        _logger = logger;
    }

    /// <inheritdoc />
    public async Task<ToolExecutionResult> InvokeAsync(ToolDescriptor tool, ToolExecutionRequest request, CancellationToken cancellationToken = default)
    {
        ArgumentNullException.ThrowIfNull(tool);
        ArgumentNullException.ThrowIfNull(request);

        var sw = Stopwatch.StartNew();
        using var timeoutCts = CancellationTokenSource.CreateLinkedTokenSource(cancellationToken);
        timeoutCts.CancelAfter(TimeSpan.FromSeconds(tool.Metadata.TimeoutSeconds));

        try
        {
            var client = _httpClientFactory.CreateClient(HttpClientName);
            using var httpRequest = new HttpRequestMessage(HttpMethod.Post, tool.Metadata.Endpoint)
            {
                Content = JsonContent.Create(new
                {
                    correlationId = request.CorrelationId,
                    causationId = request.CausationId,
                    parameters = request.Parameters,
                }),
            };
            httpRequest.Headers.TryAddWithoutValidation("X-Correlation-Id", request.CorrelationId);
            if (request.CausationId is not null)
                httpRequest.Headers.TryAddWithoutValidation("X-Causation-Id", request.CausationId);
            if (request.IdempotencyKey is not null)
                httpRequest.Headers.TryAddWithoutValidation("Idempotency-Key", request.IdempotencyKey);

            using var response = await client.SendAsync(httpRequest, timeoutCts.Token).ConfigureAwait(false);
            sw.Stop();

            if (!response.IsSuccessStatusCode)
            {
                return ToolExecutionResult.Fail(tool, request.CorrelationId,
                    $"HTTP_{(int)response.StatusCode}", $"tool returned {(int)response.StatusCode}", sw.Elapsed);
            }

            var body = await response.Content.ReadAsStringAsync(timeoutCts.Token).ConfigureAwait(false);
            JsonNode? output = string.IsNullOrWhiteSpace(body) ? null : JsonNode.Parse(body);
            return ToolExecutionResult.Ok(tool, request.CorrelationId, output, sw.Elapsed);
        }
        catch (OperationCanceledException) when (!cancellationToken.IsCancellationRequested)
        {
            sw.Stop();
            _logger.LogWarning("tool.invoke.timeout tool={Tool} timeoutSeconds={Timeout}", tool.Tool, tool.Metadata.TimeoutSeconds);
            return ToolExecutionResult.Fail(tool, request.CorrelationId, "TIMEOUT", "tool execution timed out", sw.Elapsed);
        }
        catch (Exception ex) when (ex is HttpRequestException or System.Text.Json.JsonException)
        {
            sw.Stop();
            _logger.LogError(ex, "tool.invoke.error tool={Tool}", tool.Tool);
            return ToolExecutionResult.Fail(tool, request.CorrelationId, "TRANSPORT_ERROR", ex.Message, sw.Elapsed);
        }
    }
}

/// <summary>
/// In-process delegate invoker for co-located tools and tests. Register handlers by tool id;
/// unregistered tools fail closed with <c>NO_HANDLER</c>.
/// </summary>
public sealed class DelegateToolInvoker : IToolInvoker
{
    private readonly Dictionary<string, Func<ToolDescriptor, ToolExecutionRequest, CancellationToken, Task<JsonNode?>>> _handlers =
        new(StringComparer.OrdinalIgnoreCase);

    /// <summary>Registers an in-process handler for a tool id.</summary>
    public DelegateToolInvoker Register(string tool, Func<ToolDescriptor, ToolExecutionRequest, CancellationToken, Task<JsonNode?>> handler)
    {
        _handlers[tool] = handler;
        return this;
    }

    /// <inheritdoc />
    public async Task<ToolExecutionResult> InvokeAsync(ToolDescriptor tool, ToolExecutionRequest request, CancellationToken cancellationToken = default)
    {
        var sw = Stopwatch.StartNew();
        if (!_handlers.TryGetValue(tool.Tool, out var handler))
        {
            sw.Stop();
            return ToolExecutionResult.Fail(tool, request.CorrelationId, "NO_HANDLER", $"no in-process handler for '{tool.Tool}'", sw.Elapsed);
        }

        try
        {
            var output = await handler(tool, request, cancellationToken).ConfigureAwait(false);
            sw.Stop();
            return ToolExecutionResult.Ok(tool, request.CorrelationId, output, sw.Elapsed);
        }
        catch (Exception ex)
        {
            sw.Stop();
            return ToolExecutionResult.Fail(tool, request.CorrelationId, "HANDLER_ERROR", ex.Message, sw.Elapsed);
        }
    }
}
