using Microsoft.Extensions.Logging;
using System.Collections.Concurrent;

namespace DevinAI.Integration.Module.Services;

public class DevinAIService : IDevinAIService
{
    private readonly ILogger<DevinAIService> _logger;
    private readonly IHttpClientFactory _httpClientFactory;
    private readonly ConcurrentDictionary<string, SessionInfo> _sessions = new();
    private readonly ConcurrentDictionary<string, List<Message>> _sessionMessages = new();
    private readonly ConcurrentDictionary<string, TaskResult> _tasks = new();
    private IntegrationConfig _config;

    public DevinAIService(ILogger<DevinAIService> logger, IHttpClientFactory httpClientFactory)
    {
        _logger = logger;
        _httpClientFactory = httpClientFactory;
        _config = new IntegrationConfig(
            "https://api.devin.ai",
            "",
            10,
            60,
            true
        );
    }

    public Task<SessionInfo> CreateSessionAsync(SessionCreateRequest request)
    {
        _logger.LogInformation("Creating Devin AI session for user {UserId}", request.UserId);
        
        var sessionId = $"DEVIN-{Guid.NewGuid():N}".Substring(0, 20);
        var session = new SessionInfo(
            sessionId,
            request.UserId,
            "Active",
            DateTime.UtcNow,
            null,
            0,
            request.Purpose,
            request.Context ?? new Dictionary<string, string>()
        );

        _sessions[sessionId] = session;
        _sessionMessages[sessionId] = new List<Message>();

        return Task.FromResult(session);
    }

    public Task<SessionInfo> GetSessionAsync(string sessionId)
    {
        _logger.LogInformation("Getting session {SessionId}", sessionId);
        
        if (_sessions.TryGetValue(sessionId, out var session))
            return Task.FromResult(session);
        
        throw new KeyNotFoundException($"Session {sessionId} not found");
    }

    public Task<IEnumerable<SessionInfo>> GetActiveSessionsAsync()
    {
        _logger.LogInformation("Getting active sessions");
        return Task.FromResult<IEnumerable<SessionInfo>>(
            _sessions.Values.Where(s => s.Status == "Active")
        );
    }

    public Task<bool> EndSessionAsync(string sessionId)
    {
        _logger.LogInformation("Ending session {SessionId}", sessionId);
        
        if (_sessions.TryGetValue(sessionId, out var session))
        {
            _sessions[sessionId] = session with { Status = "Ended", EndedAt = DateTime.UtcNow };
            return Task.FromResult(true);
        }

        return Task.FromResult(false);
    }

    public Task<MessageResponse> SendMessageAsync(string sessionId, MessageRequest request)
    {
        _logger.LogInformation("Sending message to session {SessionId}", sessionId);
        
        if (!_sessions.TryGetValue(sessionId, out var session))
            throw new KeyNotFoundException($"Session {sessionId} not found");

        var messageId = $"MSG-{Guid.NewGuid():N}".Substring(0, 16);
        var userMessage = new Message(messageId, request.Content, request.Role ?? "user", DateTime.UtcNow, null);
        
        if (_sessionMessages.TryGetValue(sessionId, out var messages))
            messages.Add(userMessage);

        var responseId = $"MSG-{Guid.NewGuid():N}".Substring(0, 16);
        var response = new MessageResponse(
            responseId,
            $"I understand your request regarding: {request.Content.Substring(0, Math.Min(50, request.Content.Length))}... I'll help you with that.",
            "assistant",
            DateTime.UtcNow,
            new Dictionary<string, object> { ["model"] = "devin-v2" }
        );

        var assistantMessage = new Message(response.MessageId, response.Content, response.Role, response.Timestamp, response.Metadata);
        messages?.Add(assistantMessage);

        _sessions[sessionId] = session with { MessageCount = session.MessageCount + 2 };

        return Task.FromResult(response);
    }

    public Task<IEnumerable<Message>> GetSessionMessagesAsync(string sessionId)
    {
        _logger.LogInformation("Getting messages for session {SessionId}", sessionId);
        
        if (_sessionMessages.TryGetValue(sessionId, out var messages))
            return Task.FromResult<IEnumerable<Message>>(messages);
        
        return Task.FromResult<IEnumerable<Message>>(Enumerable.Empty<Message>());
    }

    public Task<TaskResult> ExecuteTaskAsync(TaskExecutionRequest request)
    {
        _logger.LogInformation("Executing task {TaskType}", request.TaskType);
        
        var taskId = $"TASK-{Guid.NewGuid():N}".Substring(0, 16);
        var result = new TaskResult(
            taskId,
            "Completed",
            new { success = true, output = "Task executed successfully" },
            DateTime.UtcNow.AddSeconds(-5),
            DateTime.UtcNow,
            null,
            new Dictionary<string, object> { ["logs"] = "Task completed without errors" }
        );

        _tasks[taskId] = result;
        return Task.FromResult(result);
    }

    public Task<TaskStatus> GetTaskStatusAsync(string taskId)
    {
        _logger.LogInformation("Getting status for task {TaskId}", taskId);
        
        if (_tasks.TryGetValue(taskId, out var task))
        {
            return Task.FromResult(new TaskStatus(
                taskId,
                task.Status,
                task.Status == "Completed" ? 100 : 50,
                task.Status == "Completed" ? "Done" : "Processing",
                task.StartedAt,
                task.CompletedAt
            ));
        }

        throw new KeyNotFoundException($"Task {taskId} not found");
    }

    public Task<IEnumerable<TaskSummary>> GetTaskHistoryAsync(DateTime from, DateTime to)
    {
        _logger.LogInformation("Getting task history from {From} to {To}", from, to);
        
        var summaries = _tasks.Values
            .Where(t => t.StartedAt >= from && t.StartedAt <= to)
            .Select(t => new TaskSummary(
                t.TaskId,
                "General",
                t.Status,
                t.StartedAt,
                t.CompletedAt,
                t.CompletedAt.HasValue ? t.CompletedAt.Value - t.StartedAt : TimeSpan.Zero
            ))
            .ToList();

        return Task.FromResult<IEnumerable<TaskSummary>>(summaries);
    }

    public Task<CodeGenerationResult> GenerateCodeAsync(CodeGenerationRequest request)
    {
        _logger.LogInformation("Generating {Language} code", request.Language);
        
        var code = $@"// Generated {request.Language} code
// Description: {request.Description}
// Framework: {request.Framework ?? "None"}

public class GeneratedClass
{{
    public void Execute()
    {{
        // Implementation based on requirements
        Console.WriteLine(""Generated code executed"");
    }}
}}";

        return Task.FromResult(new CodeGenerationResult(
            code,
            request.Language,
            new[] { "GeneratedClass.cs" },
            "Generated a basic class structure based on your requirements.",
            0.85
        ));
    }

    public Task<CodeReviewResult> ReviewCodeAsync(CodeReviewRequest request)
    {
        _logger.LogInformation("Reviewing {Language} code", request.Language);
        
        var issues = new List<CodeIssue>
        {
            new("Info", "Style", "Consider using more descriptive variable names", 5, null)
        };

        var suggestions = new List<CodeSuggestion>
        {
            new("Performance", "Consider caching frequently accessed data", null),
            new("Security", "Validate all user inputs", null)
        };

        return Task.FromResult(new CodeReviewResult(
            "Code review completed. Overall quality is good with minor suggestions.",
            issues,
            suggestions,
            0.85
        ));
    }

    public Task<DevinAIHealth> GetServiceHealthAsync()
    {
        _logger.LogInformation("Getting Devin AI service health");
        
        return Task.FromResult(new DevinAIHealth(
            "Healthy",
            _sessions.Values.Count(s => s.Status == "Active"),
            _tasks.Values.Count(t => t.Status == "Running"),
            125.5,
            DateTime.UtcNow
        ));
    }

    public Task<UsageReport> GetUsageReportAsync(DateTime from, DateTime to)
    {
        _logger.LogInformation("Getting usage report from {From} to {To}", from, to);
        
        var periodSessions = _sessions.Values.Where(s => s.CreatedAt >= from && s.CreatedAt <= to).ToList();
        var periodTasks = _tasks.Values.Where(t => t.StartedAt >= from && t.StartedAt <= to).ToList();

        return Task.FromResult(new UsageReport(
            from, to,
            periodSessions.Count,
            periodSessions.Sum(s => s.MessageCount),
            periodTasks.Count,
            periodSessions.Where(s => s.EndedAt.HasValue)
                .Select(s => (s.EndedAt!.Value - s.CreatedAt).TotalMinutes)
                .DefaultIfEmpty(0)
                .Average(),
            new Dictionary<string, int>
            {
                ["CodeGeneration"] = periodTasks.Count / 3,
                ["CodeReview"] = periodTasks.Count / 3,
                ["General"] = periodTasks.Count / 3
            }
        ));
    }

    public Task<bool> ConfigureIntegrationAsync(IntegrationConfig config)
    {
        _logger.LogInformation("Configuring Devin AI integration");
        _config = config;
        return Task.FromResult(true);
    }
}
