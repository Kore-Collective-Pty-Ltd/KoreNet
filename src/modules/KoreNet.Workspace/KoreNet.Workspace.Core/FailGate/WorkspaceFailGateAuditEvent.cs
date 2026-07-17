namespace KoreNet.Workspace.Core.FailGate;

public sealed record WorkspaceFailGateAuditEvent(
    string CorrelationId,
    string Code,
    string Severity,
    string Source,
    string Message,
    DateTime TimestampUtc,
    IReadOnlyDictionary<string, string>? Context = null);
