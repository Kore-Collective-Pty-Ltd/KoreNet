namespace KoreNet.API.Services.OperatorConsole;

public interface IOperatorConsoleService
{
    Task<OperatorOverview> GetOverviewAsync(string correlationId, CancellationToken cancellationToken);
}

public sealed record OperatorOverview(
    string CorrelationId,
    DateTime GeneratedAt,
    string Mode,
    IReadOnlyList<OperatorGateCheck> Gates,
    IReadOnlyList<OperatorRunbook> Runbooks,
    IReadOnlyList<OperatorDlqSummary> Dlq);

public sealed record OperatorGateCheck(
    string Id,
    string Label,
    string State,
    string Detail,
    DateTime? ObservedAt = null);

public sealed record OperatorRunbook(
    string RunbookId,
    string Title,
    bool Executable,
    bool DisabledForExecution,
    bool ExecutionIntentRequired,
    string ConfirmationPhrase);

public sealed record OperatorDlqSummary(
    string Entity,
    long DeadLetterCount,
    DateTimeOffset? OldestEnqueuedAt,
    string Status);