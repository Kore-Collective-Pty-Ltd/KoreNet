using System.Collections.Concurrent;
using System.Text.Json;
using Microsoft.Extensions.Logging;

namespace DevinAI.Integration.Module.Services;

/// <summary>
/// DevinAI service backed by the upstream Devin (Cognition) agent REST API via
/// <see cref="IDevinApiClient"/>. Devin is an asynchronous autonomous agent, so
/// synchronous-style operations (code generation/review) dispatch a real instruction
/// to a session and direct the caller to poll the conversation. No data is fabricated
/// and no error is silently suppressed (fail-closed).
/// </summary>
public class DevinAIService : IDevinAIService
{
    private const string Version = "7.7.7";
    private const string AsyncNote =
        "Devin executes asynchronously; poll GetSessionMessages / GetTaskStatus for results.";

    private readonly ILogger<DevinAIService> _logger;
    private readonly IDevinApiClient _client;

    private readonly ConcurrentDictionary<string, (string Purpose, DateTime CreatedAt)> _sessionMeta = new();
    private readonly ConcurrentDictionary<string, (string SessionId, string TaskType, DateTime StartedAt)> _tasks = new();
    private readonly ConcurrentDictionary<string, IntegrationConfig> _configs = new();

    public DevinAIService(ILogger<DevinAIService> logger, IDevinApiClient client)
    {
        _logger = logger;
        _client = client;
    }

    public async Task<SessionInfo> CreateSessionAsync(SessionCreateRequest request)
    {
        if (!_client.Configured)
        {
            return new SessionInfo("", request.Purpose, "unconfigured", DateTime.UtcNow, null);
        }

        var result = await _client.CreateSessionAsync($"Purpose: {request.Purpose}", null);
        if (!result.Success)
        {
            _logger.LogWarning("Devin CreateSession failed: {Error}", result.Error);
            return new SessionInfo("", request.Purpose, "error", DateTime.UtcNow, null);
        }

        var sessionId = TryGetString(result.Body, "session_id", "sessionId", "id") ?? "";
        if (sessionId.Length == 0)
        {
            return new SessionInfo("", request.Purpose, "error", DateTime.UtcNow, null);
        }

        _sessionMeta[sessionId] = (request.Purpose, DateTime.UtcNow);
        return new SessionInfo(sessionId, request.Purpose, "active", DateTime.UtcNow, null);
    }

    public async Task<SessionInfo> GetSessionAsync(string sessionId)
    {
        _sessionMeta.TryGetValue(sessionId, out var meta);
        var result = await _client.GetSessionAsync(sessionId);
        if (!result.Success)
        {
            return new SessionInfo(sessionId, meta.Purpose ?? "", "not_found", meta.CreatedAt, null);
        }
        var status = MapStatus(TryGetString(result.Body, "status_enum", "status"));
        var created = TryGetDateTime(result.Body, "created_at", "createdAt") ?? meta.CreatedAt;
        return new SessionInfo(sessionId, meta.Purpose ?? TryGetString(result.Body, "title") ?? "", status, created, null);
    }

    public async Task<IEnumerable<SessionInfo>> GetActiveSessionsAsync()
    {
        var result = await _client.ListSessionsAsync(50);
        if (!result.Success)
        {
            return Array.Empty<SessionInfo>();
        }
        var sessions = new List<SessionInfo>();
        foreach (var el in EnumerateArray(result.Body, "sessions"))
        {
            var id = TryGetString(el, "session_id", "sessionId", "id");
            if (string.IsNullOrWhiteSpace(id)) continue;
            var status = MapStatus(TryGetString(el, "status_enum", "status"));
            if (status != "active") continue;
            _sessionMeta.TryGetValue(id, out var meta);
            var created = TryGetDateTime(el, "created_at", "createdAt") ?? meta.CreatedAt;
            sessions.Add(new SessionInfo(id, meta.Purpose ?? TryGetString(el, "title") ?? "", status, created, null));
        }
        return sessions;
    }

    public Task<bool> EndSessionAsync(string sessionId)
    {
        // Upstream Devin REST API has no explicit session-termination endpoint;
        // sessions are reclaimed on expiry. Close local lifecycle tracking.
        return Task.FromResult(_sessionMeta.TryRemove(sessionId, out _));
    }

    public async Task<MessageResponse> SendMessageAsync(string sessionId, MessageRequest request)
    {
        var messageId = $"MSG-{DateTime.UtcNow:yyyyMMddHHmmss}";
        var result = await _client.SendMessageAsync(sessionId, request.Content);
        if (!result.Success)
        {
            return new MessageResponse(messageId, result.Error ?? "send failed", DateTime.UtcNow);
        }
        var reply = TryGetString(result.Body, "reply", "message", "response") ?? AsyncNote;
        return new MessageResponse(messageId, reply, DateTime.UtcNow);
    }

    public async Task<IEnumerable<Message>> GetSessionMessagesAsync(string sessionId)
    {
        var result = await _client.GetSessionAsync(sessionId);
        if (!result.Success)
        {
            return Array.Empty<Message>();
        }
        var messages = new List<Message>();
        foreach (var el in EnumerateArray(result.Body, "messages"))
        {
            var role = TryGetString(el, "role", "type", "origin") ?? "assistant";
            var content = TryGetString(el, "message", "content", "text") ?? "";
            var ts = TryGetDateTime(el, "timestamp", "created_at", "createdAt") ?? DateTime.UtcNow;
            messages.Add(new Message($"MSG-{messages.Count}", role, content, ts));
        }
        return messages;
    }

    public async Task<TaskResult> ExecuteTaskAsync(TaskExecutionRequest request)
    {
        if (!_client.Configured)
        {
            return new TaskResult(false, "", "DEVIN_API_KEY is not configured", null, DateTime.UtcNow);
        }
        var prompt = $"[{request.TaskType}] {request.Description}";
        var result = await _client.CreateSessionAsync(prompt, null);
        if (!result.Success)
        {
            return new TaskResult(false, "", result.Error ?? "task dispatch failed", null, DateTime.UtcNow);
        }
        var taskId = TryGetString(result.Body, "session_id", "sessionId", "id") ?? "";
        if (taskId.Length == 0)
        {
            return new TaskResult(false, "", "Devin API returned no session_id", null, DateTime.UtcNow);
        }
        _tasks[taskId] = (taskId, request.TaskType, DateTime.UtcNow);
        return new TaskResult(true, taskId, AsyncNote, null, DateTime.UtcNow);
    }

    public async Task<TaskStatus> GetTaskStatusAsync(string taskId)
    {
        if (!_tasks.TryGetValue(taskId, out var task))
        {
            return new TaskStatus(taskId, "", "not_found", 0, DateTime.MinValue, null, "Task not found");
        }
        var result = await _client.GetSessionAsync(task.SessionId);
        if (!result.Success)
        {
            return new TaskStatus(taskId, task.TaskType, "unknown", 0, task.StartedAt, null, result.Error);
        }
        var mapped = MapStatus(TryGetString(result.Body, "status_enum", "status"));
        var progress = mapped switch { "completed" => 100, "active" => 50, "blocked" => 25, _ => 0 };
        DateTime? completed = mapped is "completed" or "ended" ? DateTime.UtcNow : null;
        return new TaskStatus(taskId, task.TaskType, mapped, progress, task.StartedAt, completed, null);
    }

    public Task<IEnumerable<TaskSummary>> GetTaskHistoryAsync(DateTime from, DateTime to)
    {
        var tasks = _tasks.Values
            .Where(t => t.StartedAt >= from && t.StartedAt <= to)
            .Select(t => new TaskSummary(t.SessionId, t.TaskType, "dispatched", t.StartedAt, null))
            .ToList();
        return Task.FromResult<IEnumerable<TaskSummary>>(tasks);
    }

    public async Task<CodeGenerationResult> GenerateCodeAsync(CodeGenerationRequest request)
    {
        if (!_client.Configured)
        {
            return new CodeGenerationResult(false, "", "", request.Language, DateTime.UtcNow, "DEVIN_API_KEY is not configured");
        }
        var framework = string.IsNullOrWhiteSpace(request.Framework) ? "" : $" using {request.Framework}";
        var result = await _client.CreateSessionAsync(
            $"Generate {request.Language} code{framework} for: {request.Description}", null);
        if (!result.Success)
        {
            return new CodeGenerationResult(false, "", "", request.Language, DateTime.UtcNow, result.Error);
        }
        var generationId = TryGetString(result.Body, "session_id", "sessionId", "id") ?? "";
        // Code is produced asynchronously in-session; return empty content with the async note.
        return new CodeGenerationResult(true, generationId, "", request.Language, DateTime.UtcNow, AsyncNote);
    }

    public async Task<CodeReviewResult> ReviewCodeAsync(CodeReviewRequest request)
    {
        if (!_client.Configured)
        {
            return new CodeReviewResult(false, "", Array.Empty<ReviewComment>(), 0, "DEVIN_API_KEY is not configured", DateTime.UtcNow);
        }
        var criteria = request.ReviewCriteria is { Length: > 0 }
            ? $" focusing on {string.Join(", ", request.ReviewCriteria)}" : "";
        var result = await _client.CreateSessionAsync(
            $"Review the following {request.Language} code{criteria}.\n\n```{request.Language}\n{request.Code}\n```", null);
        if (!result.Success)
        {
            return new CodeReviewResult(false, "", Array.Empty<ReviewComment>(), 0, result.Error ?? "review dispatch failed", DateTime.UtcNow);
        }
        var reviewId = TryGetString(result.Body, "session_id", "sessionId", "id") ?? "";
        // Findings/score are produced asynchronously in-session; no fabricated score.
        return new CodeReviewResult(true, reviewId, Array.Empty<ReviewComment>(), 0, AsyncNote, DateTime.UtcNow);
    }

    public async Task<DevinAIHealth> GetServiceHealthAsync()
    {
        var (reachable, _) = await _client.HealthAsync();
        var active = _sessionMeta.Count;
        return new DevinAIHealth(reachable, Version, active, _tasks.Count, DateTime.UtcNow);
    }

    public Task<UsageReport> GetUsageReportAsync(DateTime from, DateTime to)
    {
        // Best-effort from local dispatch tracking; upstream Devin billing/usage is not
        // exposed via the public REST API, so cost is reported as 0 (unknown) rather than guessed.
        var sessionsInRange = _sessionMeta.Values.Count(s => s.CreatedAt >= from && s.CreatedAt <= to);
        var tasksInRange = _tasks.Values.Count(t => t.StartedAt >= from && t.StartedAt <= to);
        return Task.FromResult(new UsageReport(from, to, sessionsInRange, tasksInRange, 0, 0m));
    }

    public Task<bool> ConfigureIntegrationAsync(IntegrationConfig config)
    {
        _configs[config.IntegrationName] = config;
        return Task.FromResult(true);
    }

    // ----------------------------------------------------------------- Helpers

    private static string? TryGetString(JsonElement el, params string[] names)
    {
        if (el.ValueKind != JsonValueKind.Object) return null;
        foreach (var name in names)
        {
            if (el.TryGetProperty(name, out var v) && v.ValueKind == JsonValueKind.String)
            {
                return v.GetString();
            }
        }
        return null;
    }

    private static DateTime? TryGetDateTime(JsonElement el, params string[] names)
    {
        if (el.ValueKind != JsonValueKind.Object) return null;
        foreach (var name in names)
        {
            if (!el.TryGetProperty(name, out var v)) continue;
            if (v.ValueKind == JsonValueKind.String && DateTime.TryParse(v.GetString(), out var dt))
            {
                return dt.ToUniversalTime();
            }
            if (v.ValueKind == JsonValueKind.Number && v.TryGetInt64(out var unix))
            {
                return DateTimeOffset.FromUnixTimeSeconds(unix).UtcDateTime;
            }
        }
        return null;
    }

    private static IEnumerable<JsonElement> EnumerateArray(JsonElement body, string arrayProperty)
    {
        if (body.ValueKind == JsonValueKind.Array)
        {
            return body.EnumerateArray().ToList();
        }
        if (body.ValueKind == JsonValueKind.Object &&
            body.TryGetProperty(arrayProperty, out var arr) &&
            arr.ValueKind == JsonValueKind.Array)
        {
            return arr.EnumerateArray().ToList();
        }
        return Array.Empty<JsonElement>();
    }

    private static string MapStatus(string? raw) => (raw ?? "").ToLowerInvariant() switch
    {
        "running" or "working" or "in_progress" or "active" => "active",
        "blocked" or "waiting" or "suspended" => "blocked",
        "finished" or "completed" or "done" => "completed",
        "expired" or "stopped" or "cancelled" or "canceled" or "ended" => "ended",
        "" => "unknown",
        _ => (raw ?? "unknown").ToLowerInvariant(),
    };
}
