namespace MicrosoftFabric.Integration.Module.Services;

public interface IMicrosoftFabricIntegrationService
{
    Task<HealthCheckResult> GetHealthAsync();
    Task<ServiceResult> ProcessAsync(ServiceRequest request, CancellationToken cancellationToken = default);
    Task<FabricWorkspaceSnapshot> GetWorkspaceSnapshotAsync(CancellationToken cancellationToken = default);
}

public record ServiceRequest(string Operation, Dictionary<string, object> Parameters);
public record ServiceResult(bool Success, string Message, Dictionary<string, object> Data);

// Workspace Types
public record CreateWorkspaceRequest(string Name, string? Description = null, string? CapacityId = null);
public record WorkspaceResult(bool Success, string? WorkspaceId, string? ErrorMessage);
public record WorkspaceInfo(string WorkspaceId, string Name, string? Description, string CapacityId, string State, DateTime CreatedAt);
public record WorkspaceUpdate(string? Name = null, string? Description = null);

// Lakehouse Types
public record CreateLakehouseRequest(string WorkspaceId, string Name, string? Description = null);
public record LakehouseResult(bool Success, string? LakehouseId, string? ErrorMessage);
public record LakehouseInfo(string LakehouseId, string Name, string WorkspaceId, string SQLEndpoint, string OneLakeFilesPath, string OneLakeTablesPath, DateTime CreatedAt);
public record TableInfo(string TableName, string Schema, long RowCount, long SizeBytes, string Format, DateTime LastModified);

// Pipeline Types
public record CreatePipelineRequest(string WorkspaceId, string Name, string Definition, string? Description = null);
public record PipelineResult(bool Success, string? PipelineId, string? ErrorMessage);
public record PipelineInfo(string PipelineId, string Name, string WorkspaceId, string State, DateTime CreatedAt, DateTime? LastRunAt);
public record PipelineRunResult(bool Success, string? RunId, string? ErrorMessage);
public record PipelineRunStatus(string RunId, string Status, DateTime StartedAt, DateTime? CompletedAt, string? ErrorMessage, Dictionary<string, object>? Output);

// Notebook Types
public record CreateNotebookRequest(string WorkspaceId, string Name, string Content, string Language = "python", string? Description = null);
public record NotebookResult(bool Success, string? NotebookId, string? ErrorMessage);
public record NotebookInfo(string NotebookId, string Name, string WorkspaceId, string Language, DateTime CreatedAt, DateTime? LastRunAt);
public record NotebookRunResult(bool Success, string? RunId, string? ErrorMessage);
public record NotebookRunStatus(string RunId, string Status, DateTime StartedAt, DateTime? CompletedAt, string? Output, string? ErrorMessage);

// Dataflow Types
public record CreateDataflowRequest(string WorkspaceId, string Name, string Definition, string? Description = null);
public record DataflowResult(bool Success, string? DataflowId, string? ErrorMessage);
public record DataflowInfo(string DataflowId, string Name, string WorkspaceId, string State, DateTime CreatedAt, DateTime? LastRefreshAt);
public record DataflowRefreshResult(bool Success, string? RefreshId, string? ErrorMessage);
public record DataflowRefreshStatus(string RefreshId, string Status, DateTime StartedAt, DateTime? CompletedAt, string? ErrorMessage);

// Semantic Model Types
public record CreateSemanticModelRequest(string WorkspaceId, string Name, string Definition, string? Description = null);
public record SemanticModelResult(bool Success, string? ModelId, string? ErrorMessage);
public record SemanticModelInfo(string ModelId, string Name, string WorkspaceId, string State, DateTime CreatedAt, DateTime? LastRefreshAt);

// Report Types
public record CreateReportRequest(string WorkspaceId, string Name, string SemanticModelId, string Definition);
public record ReportResult(bool Success, string? ReportId, string? ErrorMessage);
public record ReportInfo(string ReportId, string Name, string WorkspaceId, string SemanticModelId, DateTime CreatedAt);
public record EmbedToken(string Token, string EmbedUrl, DateTime ExpiresAt);

// SQL Types
public record SQLEndpointInfo(string EndpointId, string ConnectionString, string Server, string Database, string Status);
public record QueryResult(bool Success, IEnumerable<Dictionary<string, object>>? Rows, int RowCount, long ExecutionTimeMs, string? ErrorMessage);

// Capacity Types
public record CapacityInfo(string CapacityId, string Name, string Sku, string Region, string State, int WorkspaceCount);

public record FabricWorkspaceSnapshot(
    FabricWorkspace Workspace,
    FabricCapacity Capacity,
    IReadOnlyList<FabricItem> Items,
    int RunningJobs,
    DateTime TimestampUtc);

public record HealthCheckResult(
    bool IsHealthy,
    string Version,
    DateTime Timestamp,
    int ActiveWorkspaces,
    int RunningPipelines,
    string? WorkspaceId,
    string? CapacityId,
    string? CapacityState,
    int ItemCount,
    string? ErrorMessage);
