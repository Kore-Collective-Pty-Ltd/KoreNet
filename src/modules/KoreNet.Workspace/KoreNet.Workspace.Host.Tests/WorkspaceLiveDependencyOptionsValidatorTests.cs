using FluentAssertions;
using KoreNet.Workspace.Core.FailGate;
using KoreNet.Workspace.Infrastructure.Configuration;
using Xunit;

namespace KoreNet.Workspace.Host.Tests;

public sealed class WorkspaceLiveDependencyOptionsValidatorTests
{
    [Fact]
    public void Validate_FailsClosed_WhenAnyRequiredEndpointIsMissing()
    {
        var validator = new WorkspaceLiveDependencyOptionsValidator();
        var options = new WorkspaceLiveDependencyOptions
        {
            DashboardEndpoint = "https://dashboard.live",
            WorkflowEndpoint = "https://workflow.live",
            AccountingEndpoint = "https://accounting.live",
            SignatureEndpoint = "",
            AuditEndpoint = "https://audit.live"
        };

        var result = validator.Validate(null, options);

        result.Failed.Should().BeTrue();
        result.Failures.Should().Contain(f => f.StartsWith(WorkspaceFailGateCodes.MissingSignatureEndpoint));
    }
}
