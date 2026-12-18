namespace KoreNet.Workspace.Infrastructure.Configuration;

public sealed class WorkspaceLiveDependencyOptions
{
    public const string SectionName = "Workspace:LiveDependencies";

    public string? DashboardEndpoint { get; set; }

    public string? WorkflowEndpoint { get; set; }

    public string? AccountingEndpoint { get; set; }

    public string? SignatureEndpoint { get; set; }

    public string? AuditEndpoint { get; set; }
}
