namespace DevinAI.Integration.Module.Services;

public interface IDevinAIIntegrationService
{
    // Health
    Task<HealthCheckResult> GetHealthAsync();
    
    // Session Management
    Task<SessionResult> CreateSessionAsync(CreateSessionRequest request);
    Task<IntgSessionInfo> GetSessionAsync(string sessionId);
    Task<IEnumerable<IntgSessionInfo>> ListSessionsAsync(SessionQueryRequest query);
    Task<bool> EndSessionAsync(string sessionId);
    
    // Task Execution
    Task<IntgTaskResult> SubmitTaskAsync(SubmitTaskRequest request);
    Task<IntgTaskStatus> GetTaskStatusAsync(string taskId);
    Task<IEnumerable<TaskInfo>> GetTasksForSessionAsync(string sessionId);
    Task<bool> CancelTaskAsync(string taskId);
    
    // Code Operations
    Task<CodeAnalysisResult> AnalyzeCodeAsync(CodeAnalysisRequest request);
    Task<IntgCodeGenerationResult> GenerateCodeAsync(IntgCodeGenerationRequest request);
    Task<IntgCodeReviewResult> ReviewCodeAsync(IntgCodeReviewRequest request);
    Task<RefactoringResult> RefactorCodeAsync(RefactoringRequest request);
    
    // Repository Operations
    Task<RepoConnectionResult> ConnectRepositoryAsync(ConnectRepoRequest request);
    Task<IEnumerable<RepoInfo>> ListConnectedReposAsync();
    Task<bool> DisconnectRepositoryAsync(string repoId);
    Task<PRResult> CreatePullRequestAsync(CreatePRRequest request);
    
    // Conversation
    Task<ConversationResult> SendMessageAsync(SendMessageRequest request);
    Task<IEnumerable<IntgMessage>> GetConversationHistoryAsync(string sessionId, int limit = 50);
    Task<bool> ClearConversationAsync(string sessionId);
    
    // File Operations
    Task<FileOperationResult> ReadFileAsync(string sessionId, string filePath);
    Task<FileOperationResult> WriteFileAsync(string sessionId, string filePath, string content);
    Task<IEnumerable<IntgFileInfo>> ListFilesAsync(string sessionId, string path);
    Task<SearchResult> SearchCodeAsync(string sessionId, SearchRequest request);
    
    // Shell Operations
    Task<ShellResult> ExecuteCommandAsync(string sessionId, string command, int? timeout = null);
    Task<ShellResult> GetShellOutputAsync(string sessionId, string shellId);
    
    // Webhooks & Events
    Task<bool> RegisterWebhookAsync(WebhookRegistration registration);
    Task<bool> UnregisterWebhookAsync(string webhookId);
    Task<IEnumerable<WebhookInfo>> ListWebhooksAsync();
}

// Session Types
public record CreateSessionRequest(string ProjectName, string? RepoUrl = null, Dictionary<string, object>? Config = null);
public record SessionResult(bool Success, string? SessionId, string? SessionUrl, string? ErrorMessage);
public record IntgSessionInfo(string SessionId, string ProjectName, string Status, DateTime CreatedAt, DateTime? LastActivityAt, string? RepoUrl);

public record SessionQueryRequest(string? Status = null, DateTime? From = null, DateTime? To = null, int Limit = 50);

// Task Types
public record SubmitTaskRequest(string SessionId, string Description, string? Context = null, Dictionary<string, object>? Parameters = null);
public record IntgTaskResult(bool Success, string? TaskId, string? ErrorMessage);
public record IntgTaskStatus(string TaskId, string Status, string? CurrentStep, int? Progress, DateTime StartedAt, DateTime? CompletedAt, string? Result, string? Error);
public record TaskInfo(string TaskId, string Description, string Status, DateTime CreatedAt, DateTime? CompletedAt);

// Code Types
public record CodeAnalysisRequest(string SessionId, string Code, string Language, IEnumerable<string>? AnalysisTypes = null);
public record CodeAnalysisResult(bool Success, IEnumerable<AnalysisFinding> Findings, CodeMetrics? Metrics, string? ErrorMessage);
public record AnalysisFinding(string Type, string Severity, string Message, int? Line, int? Column, string? Suggestion);
public record CodeMetrics(int Lines, int Functions, int Classes, double Complexity, double Maintainability);

public record IntgCodeGenerationRequest(string SessionId, string Description, string Language, string? Context = null, Dictionary<string, object>? Constraints = null);
public record IntgCodeGenerationResult(bool Success, string? GeneratedCode, string? Explanation, string? ErrorMessage);

public record IntgCodeReviewRequest(string SessionId, string Code, string Language, IEnumerable<string>? FocusAreas = null);
public record IntgCodeReviewResult(bool Success, IEnumerable<ReviewComment> Comments, string? Summary, string? ErrorMessage);
public record ReviewComment(string Type, string Message, int? StartLine, int? EndLine, string? Suggestion);

public record RefactoringRequest(string SessionId, string Code, string Language, string RefactoringType, Dictionary<string, object>? Options = null);
public record RefactoringResult(bool Success, string? RefactoredCode, IEnumerable<string> Changes, string? ErrorMessage);

// Repository Types
public record ConnectRepoRequest(string RepoUrl, string? Branch = null, Dictionary<string, string>? Credentials = null);
public record RepoConnectionResult(bool Success, string? RepoId, string? ErrorMessage);
public record RepoInfo(string RepoId, string RepoUrl, string Branch, DateTime ConnectedAt, string Status);
public record CreatePRRequest(string SessionId, string Title, string Description, string SourceBranch, string TargetBranch);
public record PRResult(bool Success, string? PRUrl, int? PRNumber, string? ErrorMessage);

// Conversation Types
public record SendMessageRequest(string SessionId, string Message, IEnumerable<string>? Attachments = null);
public record ConversationResult(bool Success, string? Response, string? ErrorMessage);
public record IntgMessage(string Role, string Content, DateTime Timestamp, IEnumerable<string>? Attachments);

// File Types
public record FileOperationResult(bool Success, string? Content, string? ErrorMessage);
public record IntgFileInfo(string Name, string Path, string Type, long Size, DateTime ModifiedAt);
public record SearchRequest(string Query, string? Path = null, bool? Regex = null, int? MaxResults = null);
public record SearchResult(bool Success, IEnumerable<SearchMatch> Matches, string? ErrorMessage);
public record SearchMatch(string FilePath, int Line, string Content, string? Context);

// Shell Types
public record ShellResult(bool Success, string? Output, string? Error, int? ExitCode);

// Webhook Types
public record WebhookRegistration(string Url, IEnumerable<string> Events, string? Secret = null);
public record WebhookInfo(string WebhookId, string Url, IEnumerable<string> Events, DateTime CreatedAt, bool IsActive);

public record HealthCheckResult(bool IsHealthy, string Version, DateTime Timestamp, int ActiveSessions, int PendingTasks);
