using FluentAssertions;
using KoreNet.Workspace.Application.Services;
using KoreNet.Workspace.Core.FailGate;
using KoreNet.Workspace.Host.Controllers;
using KoreNet.Workspace.Infrastructure.Configuration;
using KoreNet.Workspace.Infrastructure.Services;
using Microsoft.Extensions.Logging.Abstractions;
using Microsoft.Extensions.Options;
using Xunit;

namespace KoreNet.Workspace.Host.Tests;

public sealed class WorkspaceDashboardControllerTests
{
    [Fact]
    public async Task Get_FailsClosed_WhenCorrelationIdHeaderMissing()
    {
        var options = Options.Create(new WorkspaceLiveDependencyOptions
        {
            DashboardEndpoint = "https://dashboard.live",
            WorkflowEndpoint = "https://workflow.live",
            AccountingEndpoint = "https://accounting.live",
            SignatureEndpoint = "https://signature.live",
            AuditEndpoint = "https://audit.live"
        });

        using var httpClient = new HttpClient();
        var gateway = new WorkspaceLiveGateway(httpClient, options, NullLogger<WorkspaceLiveGateway>.Instance);
        var service = new WorkspaceDashboardService(gateway);
        var controller = new WorkspaceDashboardController(service);

        var act = async () => await controller.Get(null, CancellationToken.None);

        var ex = await act.Should().ThrowAsync<WorkspaceFailGateException>();
        ex.Which.Code.Should().Be(WorkspaceFailGateCodes.MissingCorrelationId);
    }
}
