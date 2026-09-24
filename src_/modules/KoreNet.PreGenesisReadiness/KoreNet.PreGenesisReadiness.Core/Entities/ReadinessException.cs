using KoreNet.Persistence.Postgres.Abstractions;
using KoreNet.PreGenesisReadiness.Core.Enums;

namespace KoreNet.PreGenesisReadiness.Core.Entities;

/// <summary>
/// Recorded exception with attribution to a named dependency, module, workflow, or integration.
/// Persisted in readiness_exceptions schema.
/// </summary>
public sealed class ReadinessException : BaseEntity
{
    public Guid RunId { get; private set; }
    public ReadinessDomain Domain { get; private set; }
    public string ExceptionType { get; private set; } = string.Empty;
    public string Message { get; private set; } = string.Empty;
    public string AttributedTo { get; private set; } = string.Empty;
    public string AttributedModule { get; private set; } = string.Empty;
    public string? AttributedWorkflow { get; private set; }
    public string? AttributedIntegration { get; private set; }
    public bool IsBlocker { get; private set; }
    public string? StackTrace { get; private set; }
    public string? ContextJson { get; private set; }

    private ReadinessException() { }

    public static ReadinessException Create(
        Guid tenantId,
        Guid runId,
        ReadinessDomain domain,
        string exceptionType,
        string message,
        string attributedTo,
        string attributedModule,
        bool isBlocker,
        string? attributedWorkflow = null,
        string? attributedIntegration = null,
        string? stackTrace = null,
        string? contextJson = null,
        string actor = "readiness-engine")
    {
        var ex = new ReadinessException
        {
            RunId = runId,
            Domain = domain,
            ExceptionType = exceptionType,
            Message = message,
            AttributedTo = attributedTo,
            AttributedModule = attributedModule,
            IsBlocker = isBlocker,
            AttributedWorkflow = attributedWorkflow,
            AttributedIntegration = attributedIntegration,
            StackTrace = stackTrace,
            ContextJson = contextJson
        };
        ex.SetTenant(tenantId);
        ex.SetAudit(actor);
        return ex;
    }
}
