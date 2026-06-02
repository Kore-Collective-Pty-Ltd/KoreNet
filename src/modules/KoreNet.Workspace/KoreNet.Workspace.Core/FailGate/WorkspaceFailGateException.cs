namespace KoreNet.Workspace.Core.FailGate;

public sealed class WorkspaceFailGateException : Exception
{
    public WorkspaceFailGateException(
        string code,
        string message,
        string correlationId,
        int statusCode = 503,
        string severity = "HIGH",
        Exception? innerException = null)
        : base(message, innerException)
    {
        Code = code;
        CorrelationId = correlationId;
        StatusCode = statusCode;
        Severity = severity;
    }

    public string Code { get; }

    public string CorrelationId { get; }

    public int StatusCode { get; }

    public string Severity { get; }
}
