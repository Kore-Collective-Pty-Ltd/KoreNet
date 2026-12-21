using System.Text.Json.Nodes;

namespace KoreNet.Platform.Contracts;

/// <summary>
/// The unified tool execution request. Every tool — regardless of implementation —
/// is invoked with this shape, always carrying the correlation standard.
/// </summary>
public sealed class ToolExecutionRequest
{
    public required string CorrelationId { get; init; }

    public string? CausationId { get; init; }

    /// <summary>Tool-specific parameters as a JSON object.</summary>
    public JsonObject Parameters { get; init; } = new();

    /// <summary>Optional idempotency key so retries do not double-execute side effects.</summary>
    public string? IdempotencyKey { get; init; }
}

/// <summary>Outcome of a single tool execution.</summary>
public sealed class ToolExecutionResult
{
    public required bool Success { get; init; }

    public required string Tool { get; init; }

    public required string Version { get; init; }

    public required string CorrelationId { get; init; }

    /// <summary>Structured result payload when successful.</summary>
    public JsonNode? Output { get; init; }

    /// <summary>Machine error code when unsuccessful.</summary>
    public string? ErrorCode { get; init; }

    /// <summary>Human-readable error when unsuccessful.</summary>
    public string? ErrorMessage { get; init; }

    public TimeSpan Duration { get; init; }

    public static ToolExecutionResult Ok(ToolDescriptor tool, string correlationId, JsonNode? output, TimeSpan duration) => new()
    {
        Success = true,
        Tool = tool.Tool,
        Version = tool.Version,
        CorrelationId = correlationId,
        Output = output,
        Duration = duration,
    };

    public static ToolExecutionResult Fail(ToolDescriptor tool, string correlationId, string code, string message, TimeSpan duration) => new()
    {
        Success = false,
        Tool = tool.Tool,
        Version = tool.Version,
        CorrelationId = correlationId,
        ErrorCode = code,
        ErrorMessage = message,
        Duration = duration,
    };
}
