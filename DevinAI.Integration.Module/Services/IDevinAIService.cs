namespace DevinAI.Integration.Module.Services;

public interface IDevinAIService
{
    Task<SessionInfo> CreateSessionAsync(SessionCreateRequest request);
    Task<SessionInfo> GetSessionAsync(string sessionId);
    Task<IEnumerable<SessionInfo>> GetActiveSessionsAsync();
    Task<bool> EndSessionAsync(string sessionId);
    Task<MessageResponse> SendMessageAsync(string sessionId, MessageRequest request);
    Task<IEnumerable<Message>> GetSessionMessagesAsync(string sessionId);
    Task<TaskResult> ExecuteTaskAsync(TaskExecutionRequest request);
    Task<TaskStatus> GetTaskStatusAsync(string taskId);
    Task<IEnumerable<TaskSummary>> GetTaskHistoryAsync(DateTime from, DateTime to);
    Task<CodeGenerationResult> GenerateCodeAsync(CodeGenerationRequest request);
    Task<CodeReviewResult> ReviewCodeAsync(CodeReviewRequest request);
    Task<DevinAIHealth> GetServiceHealthAsync();
    Task<UsageReport> GetUsageReportAsync(DateTime from, DateTime to);
    Task<bool> ConfigureIntegrationAsync(IntegrationConfig config);
}

public record SessionCreateRequest(
    string UserId, string Purpose, Dictionary<string, string>? Context);

public record SessionInfo(
    string SessionId, string Purpose, string Status,
    DateTime CreatedAt, DateTime? EndedAt);

public record MessageRequest(string Content, string? Role, Dictionary<string, object>? Attachments);

public record MessageResponse(string MessageId, string Content, DateTime Timestamp);

public record Message(string MessageId, string Role, string Content, DateTime Timestamp);

public record TaskExecutionRequest(
    string TaskType, string Description,
    Dictionary<string, object> Parameters, int? Priority);

public record TaskResult(bool Success, string TaskId, string Message, Dictionary<string, object>? Artifacts, DateTime CompletedAt);

public record TaskStatus(string TaskId, string TaskType, string Status, int Progress, DateTime StartedAt, DateTime? CompletedAt, string? ErrorMessage = null);

public record TaskSummary(string TaskId, string TaskType, string Status, DateTime StartedAt, DateTime? CompletedAt);

public record CodeGenerationRequest(
    string Language, string Description,
    string? Framework, Dictionary<string, string>? Requirements);

public record CodeGenerationResult(bool Success, string GenerationId, string Code, string Language, DateTime GeneratedAt, string? ErrorMessage = null);

public record CodeReviewRequest(
    string Code, string Language, string[] ReviewCriteria);

public record CodeReviewResult(bool Success, string ReviewId, IEnumerable<ReviewComment> Comments, int Score, string Summary, DateTime ReviewedAt);

public record CodeIssue(
    string Severity, string Category, string Description,
    int? LineNumber, string? SuggestedFix);

public record CodeSuggestion(
    string Category, string Description, string? CodeSnippet);

public record DevinAIHealth(bool IsHealthy, string Version, int ActiveSessions, int QueuedTasks, DateTime Timestamp);

public record UsageReport(DateTime From, DateTime To, int TotalSessions, int TotalTasks, int TotalMessages, decimal TotalCost);

public record IntegrationConfig(string IntegrationName, string? ApiEndpoint = null, string? ApiKey = null, int MaxConcurrentSessions = 10, int SessionTimeoutMinutes = 60, bool EnableLogging = true);
