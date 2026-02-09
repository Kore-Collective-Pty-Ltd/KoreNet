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
    string SessionId, string UserId, string Status,
    DateTime CreatedAt, DateTime? EndedAt, int MessageCount,
    string Purpose, Dictionary<string, string> Context);

public record MessageRequest(string Content, string? Role, Dictionary<string, object>? Attachments);

public record MessageResponse(
    string MessageId, string Content, string Role,
    DateTime Timestamp, Dictionary<string, object>? Metadata);

public record Message(
    string MessageId, string Content, string Role,
    DateTime Timestamp, Dictionary<string, object>? Metadata);

public record TaskExecutionRequest(
    string TaskType, string Description,
    Dictionary<string, object> Parameters, int? Priority);

public record TaskResult(
    string TaskId, string Status, object? Result,
    DateTime StartedAt, DateTime? CompletedAt,
    string? ErrorMessage, Dictionary<string, object>? Artifacts);

public record TaskStatus(
    string TaskId, string Status, double Progress,
    string CurrentStep, DateTime StartedAt, DateTime? CompletedAt);

public record TaskSummary(
    string TaskId, string TaskType, string Status,
    DateTime StartedAt, DateTime? CompletedAt, TimeSpan Duration);

public record CodeGenerationRequest(
    string Language, string Description,
    string? Framework, Dictionary<string, string>? Requirements);

public record CodeGenerationResult(
    string Code, string Language, string[] Files,
    string Explanation, double Confidence);

public record CodeReviewRequest(
    string Code, string Language, string[] ReviewCriteria);

public record CodeReviewResult(
    string Summary, IEnumerable<CodeIssue> Issues,
    IEnumerable<CodeSuggestion> Suggestions, double QualityScore);

public record CodeIssue(
    string Severity, string Category, string Description,
    int? LineNumber, string? SuggestedFix);

public record CodeSuggestion(
    string Category, string Description, string? CodeSnippet);

public record DevinAIHealth(
    string Status, int ActiveSessions, int QueuedTasks,
    double AverageResponseTimeMs, DateTime LastCheck);

public record UsageReport(
    DateTime FromDate, DateTime ToDate,
    int TotalSessions, int TotalMessages, int TotalTasks,
    double AverageSessionDuration, Dictionary<string, int> TasksByType);

public record IntegrationConfig(
    string ApiEndpoint, string ApiKey, int MaxConcurrentSessions,
    int SessionTimeoutMinutes, bool EnableLogging);
