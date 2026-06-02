namespace KoreNet.Runbooks.Abstractions;

/// <summary>
/// Context envelope that orchestrators can pass when interacting with runbook surfaces.
/// </summary>
public sealed record RunbookInteractionContext(
    string CorrelationId,
    string OperatorId,
    string? ConfirmationPhrase = null,
    IReadOnlyDictionary<string, string>? Parameters = null,
    string? SourceOrchestrator = null,
    string Severity = "HIGH");

/// <summary>
/// Minimal runbook definition contract shared by modules.
/// </summary>
public sealed record RunbookDefinitionContract(
    string RunbookId,
    string Name,
    string Category,
    string Description,
    IReadOnlyList<string> RequiredParameters,
    bool RequiresConfirmation,
    string? ConfirmationTemplate);

/// <summary>
/// Canonical request contract for runbook execution across modules.
/// </summary>
public sealed record RunbookExecutionContract(
    string RunbookId,
    IReadOnlyDictionary<string, string> Parameters,
    string ConfirmationPhrase,
    string CorrelationId,
    string OperatorId,
    string Severity = "HIGH");

/// <summary>
/// Canonical result contract for runbook execution across modules.
/// </summary>
public sealed record RunbookExecutionResultContract(
    bool Success,
    string RunbookId,
    string ExecutionId,
    string Status,
    DateTime StartedAt,
    DateTime? CompletedAt,
    string? Output,
    string? ErrorMessage);

/// <summary>
/// Shared runbook interaction gateway that modules can implement/adapt.
/// </summary>
public interface IRunbookInteractionGateway
{
    Task<RunbookExecutionResultContract> ExecuteRunbookAsync(RunbookExecutionContract request, CancellationToken ct = default);
    Task<IReadOnlyList<RunbookDefinitionContract>> ListRunbooksAsync(string? category = null, string? correlationId = null, CancellationToken ct = default);
}