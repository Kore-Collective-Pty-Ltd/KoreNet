namespace KoreNet.Ops.Domain.Exceptions;

public sealed class OrchestratorUnreachableException : DomainException
{
    public OrchestratorUnreachableException(string baseUrl)
        : base($"Orchestrator at {baseUrl} is unreachable. Execution blocked per fail-closed policy.") { }

    public OrchestratorUnreachableException(string baseUrl, Exception inner)
        : base($"Orchestrator at {baseUrl} is unreachable. Execution blocked per fail-closed policy.", inner) { }
}
