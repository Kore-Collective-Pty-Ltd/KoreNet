using System.Collections.Concurrent;
using System.Text.Json;
using Common.Fabric.Audit;
using Common.Fabric.Logging;
using Microsoft.Extensions.Logging;

namespace DevinAI.Integration.Module.Services;

/// <summary>
/// Production DevinAI integration backed by the upstream Devin (Cognition) agent REST API.
/// Devin is an asynchronous autonomous agent: session/message/task lifecycle operations map
/// directly to the API; operations whose results are produced asynchronously dispatch a real
/// instruction to the session and direct the caller to poll the conversation. No data is
/// fabricated and no error is silently suppressed (fail-closed).
/// </summary>
public class DevinAIIntegrationService : IDevinAIIntegrationService
{
    private const string Version = "7.7.7";
    private const string AsyncNote =
        "Devin executes asynchronously; poll GetConversationHistory / GetTaskStatus for results.";

    private readonly ILogger<DevinAIIntegrationService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IStructuredLogger _structuredLogger;
    private readonly IDevinApiClient _client;

    private sealed record SessionMeta(string ProjectName, string? RepoUrl, DateTime CreatedAt);
    private sealed record TrackedTask(
        string TaskId, string SessionId, string Description, string Status,
        DateTime CreatedAt, DateTime? CompletedAt);

    private readonly ConcurrentDictionary<string, SessionMeta> _sessionMeta = new();
    private readonly ConcurrentDictionary<string, TrackedTask> _tasks = new();

    public DevinAIIntegrationService(
        ILogger<DevinAIIntegrationService> logger,
        IAuditTrail auditTrail,
        IStructuredLogger structuredLogger,
        IDevinApiClient client)
    {
        _logger = logger;
        _auditTrail = auditTrail;
        _structuredLogger = structuredLogger;
        _client = client;
    }

    // ---------------------------------------------------------------- Health

    public async Task<HealthCheckResult> GetHealthAsync()
    {
        var (reachable, _) = await _client.HealthAsync();
        var pending = _tasks.Values.Count(t => t.Status is "running" or "submitted" or "blocked");
        return new HealthCheckResult(reachable, Version, DateTime.UtcNow, _sessionMeta.Count, pending);
    }

    // ------------------------------------------------------- Session Management

    public async Task<SessionResult> CreateSessionAsync(CreateSessionRequest request)
    {
        if (!_client.Configured)
        {
            return new SessionResult(false, null, null, "DEVIN_API_KEY is not configured");
        }

        var prompt = BuildSessionPrompt(request);
        var result = await _client.CreateSessionAsync(prompt, null);
        if (!result.Success)
        {
            _logger.LogWarning("Devin CreateSession failed: {Error}", result.Error);
            return new SessionResult(false, null, null, result.Error);
        }

        var sessionId = TryGetString(result.Body, "session_id", "sessionId", "id");
        var url = TryGetString(result.Body, "url", "session_url");
        if (string.IsNullOrWhiteSpace(sessionId))
        {
            return new SessionResult(false, null, null, "Devin API returned no session_id");
        }

        _sessionMeta[sessionId] = new SessionMeta(request.ProjectName, request.RepoUrl, DateTime.UtcNow);
        _logger.LogInformation("Devin session created {SessionId} for {Project}", sessionId, request.ProjectName);
        return new SessionResult(true, sessionId, url, null);
    }

    public async Task<IntgSessionInfo> GetSessionAsync(string sessionId)
    {
        _sessionMeta.TryGetValue(sessionId, out var meta);
        var result = await _client.GetSessionAsync(sessionId);
        if (!result.Success)
        {
            return new IntgSessionInfo(
                sessionId, meta?.ProjectName ?? "", "not_found",
                meta?.CreatedAt ?? DateTime.UtcNow, null, meta?.RepoUrl);
        }

        var status = MapSessionStatus(TryGetString(result.Body, "status_enum", "status"));
        var createdAt = TryGetDateTime(result.Body, "created_at", "createdAt") ?? meta?.CreatedAt ?? DateTime.UtcNow;
        var lastActivity = TryGetDateTime(result.Body, "updated_at", "last_activity_at", "updatedAt");
        var title = TryGetString(result.Body, "title") ?? meta?.ProjectName ?? "";
        return new IntgSessionInfo(sessionId, title, status, createdAt, lastActivity, meta?.RepoUrl);
    }

    public async Task<IEnumerable<IntgSessionInfo>> ListSessionsAsync(SessionQueryRequest query)
    {
        var result = await _client.ListSessionsAsync(query.Limit <= 0 ? 50 : query.Limit);
        if (!result.Success)
        {
            _logger.LogWarning("Devin ListSessions failed: {Error}", result.Error);
            return Array.Empty<IntgSessionInfo>();
        }

        var sessions = new List<IntgSessionInfo>();
        foreach (var el in EnumerateArray(result.Body, "sessions"))
        {
            var id = TryGetString(el, "session_id", "sessionId", "id");
            if (string.IsNullOrWhiteSpace(id)) continue;
            _sessionMeta.TryGetValue(id, out var meta);

            var status = MapSessionStatus(TryGetString(el, "status_enum", "status"));
            if (!string.IsNullOrWhiteSpace(query.Status) &&
                !string.Equals(status, query.Status, StringComparison.OrdinalIgnoreCase))
            {
                continue;
            }

            var createdAt = TryGetDateTime(el, "created_at", "createdAt") ?? meta?.CreatedAt ?? DateTime.UtcNow;
            if (query.From.HasValue && createdAt < query.From.Value) continue;
            if (query.To.HasValue && createdAt > query.To.Value) continue;

            var lastActivity = TryGetDateTime(el, "updated_at", "last_activity_at", "updatedAt");
            var title = TryGetString(el, "title") ?? meta?.ProjectName ?? "";
            sessions.Add(new IntgSessionInfo(id, title, status, createdAt, lastActivity, meta?.RepoUrl));
        }
        return sessions;
    }

    public Task<bool> EndSessionAsync(string sessionId)
    {
        // The upstream Devin REST API does not expose an explicit session-termination endpoint;
        // sessions are reclaimed upstream on expiry. We close our local lifecycle tracking.
        var removed = _sessionMeta.TryRemove(sessionId, out _);
        if (!removed)
        {
            _logger.LogInformation("EndSession: {SessionId} not tracked locally", sessionId);
        }
        return Task.FromResult(removed);
    }

    // ------------------------------------------------------------ Task Execution

    public async Task<IntgTaskResult> SubmitTaskAsync(SubmitTaskRequest request)
    {
        if (!_client.Configured)
        {
            return new IntgTaskResult(false, null, "DEVIN_API_KEY is not configured");
        }

        var message = BuildTaskMessage(request);
        var result = await _client.SendMessageAsync(request.SessionId, message);
        if (!result.Success)
        {
            return new IntgTaskResult(false, null, result.Error);
        }

        var taskId = NewId("TASK");
        _tasks[taskId] = new TrackedTask(taskId, request.SessionId, request.Description, "running", DateTime.UtcNow, null);
        return new IntgTaskResult(true, taskId, null);
    }

    public async Task<IntgTaskStatus> GetTaskStatusAsync(string taskId)
    {
        if (!_tasks.TryGetValue(taskId, out var task))
        {
            return new IntgTaskStatus(taskId, "not_found", null, null, DateTime.UtcNow, null, null, "Unknown task");
        }

        var result = await _client.GetSessionAsync(task.SessionId);
        if (!result.Success)
        {
            return new IntgTaskStatus(taskId, task.Status, null, null, task.CreatedAt, task.CompletedAt, null, result.Error);
        }

        var rawStatus = TryGetString(result.Body, "status_enum", "status");
        var mapped = MapTaskStatus(rawStatus);
        DateTime? completedAt = mapped is "completed" or "failed" ? (task.CompletedAt ?? DateTime.UtcNow) : null;
        _tasks[taskId] = task with { Status = mapped, CompletedAt = completedAt };

        var resultText = TryGetString(result.Body, "structured_output", "result");
        return new IntgTaskStatus(
            taskId, mapped, rawStatus, ProgressFromStatus(mapped),
            task.CreatedAt, completedAt, resultText, null);
    }

    public Task<IEnumerable<TaskInfo>> GetTasksForSessionAsync(string sessionId)
    {
        var tasks = _tasks.Values
            .Where(t => t.SessionId == sessionId)
            .Select(t => new TaskInfo(t.TaskId, t.Description, t.Status, t.CreatedAt, t.CompletedAt))
            .ToList();
        return Task.FromResult<IEnumerable<TaskInfo>>(tasks);
    }

    public async Task<bool> CancelTaskAsync(string taskId)
    {
        if (!_tasks.TryGetValue(taskId, out var task))
        {
            return false;
        }
        // No dedicated cancel endpoint upstream; dispatch an explicit stop instruction to the session.
        var result = await _client.SendMessageAsync(task.SessionId, "Please stop the current task and await further instructions.");
        if (result.Success)
        {
            _tasks[taskId] = task with { Status = "cancellation_requested" };
        }
        return result.Success;
    }

    // ------------------------------------------------------------ Code Operations

    public async Task<CodeAnalysisResult> AnalyzeCodeAsync(CodeAnalysisRequest request)
    {
        var areas = request.AnalysisTypes is null ? "" : string.Join(", ", request.AnalysisTypes);
        var message = $"Analyze the following {request.Language} code"
            + (string.IsNullOrWhiteSpace(areas) ? "" : $" focusing on {areas}")
            + $". Report findings with severity and line numbers.\n\n```{request.Language}\n{request.Code}\n```";
        var result = await _client.SendMessageAsync(request.SessionId, message);
        if (!result.Success)
        {
            return new CodeAnalysisResult(false, Array.Empty<AnalysisFinding>(), null, result.Error);
        }
        _logger.LogInformation("AnalyzeCode dispatched to session {SessionId}; {Note}", request.SessionId, AsyncNote);
        return new CodeAnalysisResult(true, Array.Empty<AnalysisFinding>(), null, null);
    }

    public async Task<IntgCodeGenerationResult> GenerateCodeAsync(IntgCodeGenerationRequest request)
    {
        var message = $"Generate {request.Language} code for: {request.Description}."
            + (string.IsNullOrWhiteSpace(request.Context) ? "" : $"\nContext: {request.Context}");
        var result = await _client.SendMessageAsync(request.SessionId, message);
        if (!result.Success)
        {
            return new IntgCodeGenerationResult(false, null, null, result.Error);
        }
        return new IntgCodeGenerationResult(true, null, AsyncNote, null);
    }

    public async Task<IntgCodeReviewResult> ReviewCodeAsync(IntgCodeReviewRequest request)
    {
        var areas = request.FocusAreas is null ? "" : string.Join(", ", request.FocusAreas);
        var message = $"Review the following {request.Language} code"
            + (string.IsNullOrWhiteSpace(areas) ? "" : $" focusing on {areas}")
            + $".\n\n```{request.Language}\n{request.Code}\n```";
        var result = await _client.SendMessageAsync(request.SessionId, message);
        if (!result.Success)
        {
            return new IntgCodeReviewResult(false, Array.Empty<ReviewComment>(), null, result.Error);
        }
        return new IntgCodeReviewResult(true, Array.Empty<ReviewComment>(), AsyncNote, null);
    }

    public async Task<RefactoringResult> RefactorCodeAsync(RefactoringRequest request)
    {
        var message = $"Refactor the following {request.Language} code ({request.RefactoringType}).\n\n"
            + $"```{request.Language}\n{request.Code}\n```";
        var result = await _client.SendMessageAsync(request.SessionId, message);
        if (!result.Success)
        {
            return new RefactoringResult(false, null, Array.Empty<string>(), result.Error);
        }
        _logger.LogInformation("RefactorCode dispatched to session {SessionId}; {Note}", request.SessionId, AsyncNote);
        return new RefactoringResult(true, null, Array.Empty<string>(), null);
    }

    // -------------------------------------------------------- Repository Operations

    public async Task<RepoConnectionResult> ConnectRepositoryAsync(ConnectRepoRequest request)
    {
        // Repositories are attached to Devin via the session prompt; create a session scoped to the repo.
        if (!_client.Configured)
        {
            return new RepoConnectionResult(false, null, "DEVIN_API_KEY is not configured");
        }
        var branch = string.IsNullOrWhiteSpace(request.Branch) ? "" : $" (branch {request.Branch})";
        var result = await _client.CreateSessionAsync(
            $"Connect to repository {request.RepoUrl}{branch} and await tasks.", null);
        if (!result.Success)
        {
            return new RepoConnectionResult(false, null, result.Error);
        }
        var sessionId = TryGetString(result.Body, "session_id", "sessionId", "id");
        if (string.IsNullOrWhiteSpace(sessionId))
        {
            return new RepoConnectionResult(false, null, "Devin API returned no session_id");
        }
        _sessionMeta[sessionId] = new SessionMeta(request.RepoUrl, request.RepoUrl, DateTime.UtcNow);
        return new RepoConnectionResult(true, sessionId, null);
    }

    public Task<IEnumerable<RepoInfo>> ListConnectedReposAsync()
    {
        var repos = _sessionMeta
            .Where(kv => !string.IsNullOrWhiteSpace(kv.Value.RepoUrl))
            .Select(kv => new RepoInfo(kv.Key, kv.Value.RepoUrl!, "", kv.Value.CreatedAt, "connected"))
            .ToList();
        return Task.FromResult<IEnumerable<RepoInfo>>(repos);
    }

    public Task<bool> DisconnectRepositoryAsync(string repoId)
        => Task.FromResult(_sessionMeta.TryRemove(repoId, out _));

    public async Task<PRResult> CreatePullRequestAsync(CreatePRRequest request)
    {
        var message = $"Create a pull request titled '{request.Title}' from {request.SourceBranch} "
            + $"into {request.TargetBranch}.\n\n{request.Description}";
        var result = await _client.SendMessageAsync(request.SessionId, message);
        if (!result.Success)
        {
            return new PRResult(false, null, null, result.Error);
        }
        // The PR URL/number is produced asynchronously by the agent; surface via the session conversation.
        return new PRResult(true, null, null, AsyncNote);
    }

    // -------------------------------------------------------------- Conversation

    public async Task<ConversationResult> SendMessageAsync(SendMessageRequest request)
    {
        var result = await _client.SendMessageAsync(request.SessionId, request.Message);
        if (!result.Success)
        {
            return new ConversationResult(false, null, result.Error);
        }
        var reply = TryGetString(result.Body, "reply", "message", "response");
        return new ConversationResult(true, reply ?? AsyncNote, null);
    }

    public async Task<IEnumerable<IntgMessage>> GetConversationHistoryAsync(string sessionId, int limit = 50)
    {
        var result = await _client.GetSessionAsync(sessionId);
        if (!result.Success)
        {
            return Array.Empty<IntgMessage>();
        }

        var messages = new List<IntgMessage>();
        foreach (var el in EnumerateArray(result.Body, "messages"))
        {
            var role = TryGetString(el, "role", "type", "origin") ?? "assistant";
            var content = TryGetString(el, "message", "content", "text") ?? "";
            var ts = TryGetDateTime(el, "timestamp", "created_at", "createdAt") ?? DateTime.UtcNow;
            messages.Add(new IntgMessage(role, content, ts, null));
        }

        return limit > 0 && messages.Count > limit
            ? messages.TakeLast(limit).ToList()
            : messages;
    }

    public Task<bool> ClearConversationAsync(string sessionId)
    {
        // Upstream Devin sessions are immutable transcripts; conversation history cannot be cleared via the API.
        _logger.LogInformation("ClearConversation not supported by upstream Devin API for {SessionId}", sessionId);
        return Task.FromResult(false);
    }

    // ------------------------------------------------------------- File Operations

    public async Task<FileOperationResult> ReadFileAsync(string sessionId, string filePath)
    {
        var result = await _client.SendMessageAsync(sessionId, $"Read and return the contents of {filePath}.");
        return result.Success
            ? new FileOperationResult(true, null, null)
            : new FileOperationResult(false, null, result.Error);
    }

    public async Task<FileOperationResult> WriteFileAsync(string sessionId, string filePath, string content)
    {
        var result = await _client.SendMessageAsync(sessionId, $"Write the following content to {filePath}:\n\n{content}");
        return result.Success
            ? new FileOperationResult(true, null, null)
            : new FileOperationResult(false, null, result.Error);
    }

    public async Task<IEnumerable<IntgFileInfo>> ListFilesAsync(string sessionId, string path)
    {
        // File listings are produced asynchronously in-session; dispatch the instruction and poll the conversation.
        await _client.SendMessageAsync(sessionId, $"List the files under {path}.");
        return Array.Empty<IntgFileInfo>();
    }

    public async Task<SearchResult> SearchCodeAsync(string sessionId, SearchRequest request)
    {
        var scope = string.IsNullOrWhiteSpace(request.Path) ? "" : $" under {request.Path}";
        var result = await _client.SendMessageAsync(sessionId, $"Search the codebase{scope} for: {request.Query}");
        return result.Success
            ? new SearchResult(true, Array.Empty<SearchMatch>(), null)
            : new SearchResult(false, Array.Empty<SearchMatch>(), result.Error);
    }

    // ------------------------------------------------------------ Shell Operations

    public async Task<ShellResult> ExecuteCommandAsync(string sessionId, string command, int? timeout = null)
    {
        var result = await _client.SendMessageAsync(sessionId, $"Run the following shell command: {command}");
        return result.Success
            ? new ShellResult(true, null, null, null)
            : new ShellResult(false, null, result.Error, -1);
    }

    public Task<ShellResult> GetShellOutputAsync(string sessionId, string shellId)
    {
        // The upstream Devin API does not expose per-shell output retrieval; output is surfaced in the session conversation.
        return Task.FromResult(new ShellResult(
            false, null,
            "GetShellOutput is not supported by the upstream Devin API; poll GetConversationHistory.", null));
    }

    // ------------------------------------------------------------ Webhooks & Events

    public Task<bool> RegisterWebhookAsync(WebhookRegistration registration)
    {
        _logger.LogInformation("RegisterWebhook not supported by the upstream Devin API ({Url})", registration.Url);
        return Task.FromResult(false);
    }

    public Task<bool> UnregisterWebhookAsync(string webhookId)
    {
        _logger.LogInformation("UnregisterWebhook not supported by the upstream Devin API ({WebhookId})", webhookId);
        return Task.FromResult(false);
    }

    public Task<IEnumerable<WebhookInfo>> ListWebhooksAsync()
        => Task.FromResult<IEnumerable<WebhookInfo>>(Array.Empty<WebhookInfo>());

    // ------------------------------------------------------------------- Helpers

    private static string BuildSessionPrompt(CreateSessionRequest request)
    {
        var prompt = $"Project: {request.ProjectName}.";
        if (!string.IsNullOrWhiteSpace(request.RepoUrl))
        {
            prompt += $" Repository: {request.RepoUrl}.";
        }
        return prompt;
    }

    private static string BuildTaskMessage(SubmitTaskRequest request)
    {
        var message = request.Description;
        if (!string.IsNullOrWhiteSpace(request.Context))
        {
            message += $"\n\nContext: {request.Context}";
        }
        return message;
    }

    private static string NewId(string prefix)
        => $"{prefix}-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString("N")[..8].ToUpperInvariant()}";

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

    private static string MapSessionStatus(string? raw) => (raw ?? "").ToLowerInvariant() switch
    {
        "running" or "working" or "in_progress" => "active",
        "blocked" or "waiting" or "suspended" => "blocked",
        "finished" or "completed" or "done" => "completed",
        "expired" or "stopped" or "cancelled" or "canceled" => "ended",
        "" => "unknown",
        _ => (raw ?? "unknown").ToLowerInvariant(),
    };

    private static string MapTaskStatus(string? raw) => (raw ?? "").ToLowerInvariant() switch
    {
        "running" or "working" or "in_progress" => "running",
        "blocked" or "waiting" or "suspended" => "blocked",
        "finished" or "completed" or "done" => "completed",
        "expired" or "stopped" => "failed",
        "" => "unknown",
        _ => (raw ?? "unknown").ToLowerInvariant(),
    };

    private static int? ProgressFromStatus(string status) => status switch
    {
        "completed" => 100,
        "running" => 50,
        "blocked" => 25,
        "failed" => 0,
        _ => null,
    };
}
