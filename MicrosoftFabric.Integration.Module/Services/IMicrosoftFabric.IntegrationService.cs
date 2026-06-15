namespace MicrosoftFabric.Integration.Module.Services;

public interface IMicrosoftFabricIntegrationService
{
    // Health
    Task<HealthCheckResult> GetHealthAsync();
    
    // Workspace Management
    Task<WorkspaceResult> CreateWorkspaceAsync(CreateWorkspaceRequest request);
    Task<WorkspaceInfo> GetWorkspaceAsync(string workspaceId);
    Task<IEnumerable<WorkspaceInfo>> ListWorkspacesAsync();
    Task<bool> UpdateWorkspaceAsync(string workspaceId, WorkspaceUpdate update);
    Task<bool> DeleteWorkspaceAsync(string workspaceId);
    
    // Lakehouse Operations
    Task<LakehouseResult> CreateLakehouseAsync(CreateLakehouseRequest request);
    Task<LakehouseInfo> GetLakehouseAsync(string workspaceId, string lakehouseId);
    Task<IEnumerable<LakehouseInfo>> ListLakehousesAsync(string workspaceId);
    Task<bool> DeleteLakehouseAsync(string workspaceId, string lakehouseId);
    Task<TableInfo> GetTableAsync(string workspaceId, string lakehouseId, string tableName);
    Task<IEnumerable<TableInfo>> ListTablesAsync(string workspaceId, string lakehouseId);
    
    // Data Pipeline Operations
    Task<PipelineResult> CreatePipelineAsync(CreatePipelineRequest request);
    Task<PipelineInfo> GetPipelineAsync(string workspaceId, string pipelineId);
    Task<IEnumerable<PipelineInfo>> ListPipelinesAsync(string workspaceId);
    Task<PipelineRunResult> RunPipelineAsync(string workspaceId, string pipelineId, Dictionary<string, object>? parameters = null);
    Task<PipelineRunStatus> GetPipelineRunStatusAsync(string workspaceId, string pipelineId, string runId);
    Task<bool> CancelPipelineRunAsync(string workspaceId, string pipelineId, string runId);
    
    // Notebook Operations
    Task<NotebookResult> CreateNotebookAsync(CreateNotebookRequest request);
    Task<NotebookInfo> GetNotebookAsync(string workspaceId, string notebookId);
    Task<IEnumerable<NotebookInfo>> ListNotebooksAsync(string workspaceId);
    Task<NotebookRunResult> RunNotebookAsync(string workspaceId, string notebookId, Dictionary<string, object>? parameters = null);
    Task<NotebookRunStatus> GetNotebookRunStatusAsync(string workspaceId, string notebookId, string runId);
    
    // Dataflow Gen2 Operations
    Task<DataflowResult> CreateDataflowAsync(CreateDataflowRequest request);
    Task<DataflowInfo> GetDataflowAsync(string workspaceId, string dataflowId);
    Task<IEnumerable<DataflowInfo>> ListDataflowsAsync(string workspaceId);
    Task<DataflowRefreshResult> RefreshDataflowAsync(string workspaceId, string dataflowId);
    Task<DataflowRefreshStatus> GetDataflowRefreshStatusAsync(string workspaceId, string dataflowId, string refreshId);
    
    // Semantic Model Operations
    Task<SemanticModelResult> CreateSemanticModelAsync(CreateSemanticModelRequest request);
    Task<SemanticModelInfo> GetSemanticModelAsync(string workspaceId, string modelId);
    Task<IEnumerable<SemanticModelInfo>> ListSemanticModelsAsync(string workspaceId);
    Task<bool> RefreshSemanticModelAsync(string workspaceId, string modelId);
    
    // Report Operations
    Task<ReportResult> CreateReportAsync(CreateReportRequest request);
    Task<ReportInfo> GetReportAsync(string workspaceId, string reportId);
    Task<IEnumerable<ReportInfo>> ListReportsAsync(string workspaceId);
    Task<EmbedToken> GetReportEmbedTokenAsync(string workspaceId, string reportId);
    
    // SQL Endpoint Operations
    Task<SQLEndpointInfo> GetSQLEndpointAsync(string workspaceId, string lakehouseId);
    Task<QueryResult> ExecuteQueryAsync(string workspaceId, string lakehouseId, string query);
    
    // Capacity Management
    Task<CapacityInfo> GetCapacityAsync(string capacityId);
    Task<IEnumerable<CapacityInfo>> ListCapacitiesAsync();
    Task<bool> AssignWorkspaceToCapacityAsync(string workspaceId, string capacityId);
}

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

public record HealthCheckResult(bool IsHealthy, string Version, DateTime Timestamp, int ActiveWorkspaces, int RunningPipelines);
