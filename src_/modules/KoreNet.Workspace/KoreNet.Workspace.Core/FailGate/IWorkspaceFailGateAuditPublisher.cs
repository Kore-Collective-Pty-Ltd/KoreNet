namespace KoreNet.Workspace.Core.FailGate;

public interface IWorkspaceFailGateAuditPublisher
{
    Task PublishAsync(WorkspaceFailGateAuditEvent auditEvent, CancellationToken ct = default);
}
