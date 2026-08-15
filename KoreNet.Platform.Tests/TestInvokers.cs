using System.Collections.Concurrent;
using System.Text.Json.Nodes;
using KoreNet.Platform.Contracts;
using KoreNet.Platform.Orchestration;

namespace KoreNet.Platform.Tests;

/// <summary>Returns a scripted sequence of results per tool, so retry/fallback paths are testable.</summary>
internal sealed class SequenceInvoker : IToolInvoker
{
    private readonly ConcurrentDictionary<string, ConcurrentQueue<Func<ToolDescriptor, ToolExecutionRequest, ToolExecutionResult>>> _scripts =
        new(StringComparer.OrdinalIgnoreCase);

    private readonly ConcurrentDictionary<string, int> _calls = new(StringComparer.OrdinalIgnoreCase);

    public int CallCount(string tool) => _calls.GetValueOrDefault(tool);

    public SequenceInvoker Then(string tool, Func<ToolDescriptor, ToolExecutionRequest, ToolExecutionResult> step)
    {
        _scripts.GetOrAdd(tool, _ => new ConcurrentQueue<Func<ToolDescriptor, ToolExecutionRequest, ToolExecutionResult>>())
            .Enqueue(step);
        return this;
    }

    public SequenceInvoker Ok(string tool, JsonNode? output = null) =>
        Then(tool, (t, r) => ToolExecutionResult.Ok(t, r.CorrelationId, output ?? new JsonObject { ["ok"] = true }, TimeSpan.FromMilliseconds(1)));

    public SequenceInvoker Timeout(string tool) =>
        Then(tool, (t, r) => ToolExecutionResult.Fail(t, r.CorrelationId, "TIMEOUT", "timed out", TimeSpan.FromMilliseconds(1)));

    public SequenceInvoker HardFail(string tool) =>
        Then(tool, (t, r) => ToolExecutionResult.Fail(t, r.CorrelationId, "HANDLER_ERROR", "boom", TimeSpan.FromMilliseconds(1)));

    public Task<ToolExecutionResult> InvokeAsync(ToolDescriptor tool, ToolExecutionRequest request, CancellationToken cancellationToken = default)
    {
        _calls.AddOrUpdate(tool.Tool, 1, (_, n) => n + 1);
        if (_scripts.TryGetValue(tool.Tool, out var q) && q.TryDequeue(out var step))
            return Task.FromResult(step(tool, request));

        // Default: succeed so unspecified tools don't fail the pipeline.
        return Task.FromResult(ToolExecutionResult.Ok(tool, request.CorrelationId, new JsonObject { ["ok"] = true }, TimeSpan.FromMilliseconds(1)));
    }
}

/// <summary>Fails the test if any tool is actually invoked (used to prove simulate never calls tools).</summary>
internal sealed class ThrowingInvoker : IToolInvoker
{
    public Task<ToolExecutionResult> InvokeAsync(ToolDescriptor tool, ToolExecutionRequest request, CancellationToken cancellationToken = default)
        => throw new InvalidOperationException($"tool '{tool.Tool}' must not be invoked");
}
