namespace KoreNet.Workspace.Core.FailGate;

public static class WorkspaceFailGateCodes
{
    public const string MissingCorrelationId = "FG-WS-REQ-001";
    public const string MissingPayload = "FG-WS-REQ-002";
    public const string MissingDashboardEndpoint = "FG-WS-STARTUP-001";
    public const string MissingWorkflowEndpoint = "FG-WS-STARTUP-002";
    public const string MissingAccountingEndpoint = "FG-WS-STARTUP-003";
    public const string MissingSignatureEndpoint = "FG-WS-STARTUP-004";
    public const string MissingAuditEndpoint = "FG-WS-STARTUP-005";
    public const string InvalidFailGateCatalog = "FG-WS-STARTUP-900";
    public const string DuplicateFailGateCode = "FG-WS-STARTUP-901";
    public const string UpstreamCallFailed = "FG-WS-UPSTREAM-001";
    public const string UpstreamPayloadInvalid = "FG-WS-UPSTREAM-002";
    public const string DependencyProbeFailed = "FG-WS-DEP-001";
    public const string AuditPublishFailed = "FG-WS-AUDIT-001";
    public const string UnhandledError = "FG-WS-UNHANDLED-001";
}
