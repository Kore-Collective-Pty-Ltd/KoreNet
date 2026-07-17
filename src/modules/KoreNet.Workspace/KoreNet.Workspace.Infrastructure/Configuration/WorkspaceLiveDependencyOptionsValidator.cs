using KoreNet.Workspace.Core.FailGate;
using Microsoft.Extensions.Options;

namespace KoreNet.Workspace.Infrastructure.Configuration;

public sealed class WorkspaceLiveDependencyOptionsValidator : IValidateOptions<WorkspaceLiveDependencyOptions>
{
    public ValidateOptionsResult Validate(string? name, WorkspaceLiveDependencyOptions options)
    {
        var failures = new List<string>();

        RequireUri(options.DashboardEndpoint, WorkspaceFailGateCodes.MissingDashboardEndpoint, "Workspace:LiveDependencies:DashboardEndpoint", failures);
        RequireUri(options.WorkflowEndpoint, WorkspaceFailGateCodes.MissingWorkflowEndpoint, "Workspace:LiveDependencies:WorkflowEndpoint", failures);
        RequireUri(options.AccountingEndpoint, WorkspaceFailGateCodes.MissingAccountingEndpoint, "Workspace:LiveDependencies:AccountingEndpoint", failures);
        RequireUri(options.SignatureEndpoint, WorkspaceFailGateCodes.MissingSignatureEndpoint, "Workspace:LiveDependencies:SignatureEndpoint", failures);
        RequireUri(options.AuditEndpoint, WorkspaceFailGateCodes.MissingAuditEndpoint, "Workspace:LiveDependencies:AuditEndpoint", failures);

        return failures.Count > 0
            ? ValidateOptionsResult.Fail(failures)
            : ValidateOptionsResult.Success;
    }

    private static void RequireUri(string? value, string code, string key, ICollection<string> failures)
    {
        if (string.IsNullOrWhiteSpace(value) || !Uri.TryCreate(value, UriKind.Absolute, out _))
        {
            failures.Add($"{code}|Missing or invalid required setting: {key}");
        }
    }
}
