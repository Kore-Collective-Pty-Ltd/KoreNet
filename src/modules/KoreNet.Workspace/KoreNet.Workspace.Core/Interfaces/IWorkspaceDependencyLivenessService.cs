namespace KoreNet.Workspace.Core.Interfaces;

public interface IWorkspaceDependencyLivenessService
{
    Task EnsureDependenciesReachableAsync(string correlationId, CancellationToken ct = default);
}