using FluentAssertions;
using KoreNet.Workspace.Core.FailGate;
using KoreNet.Workspace.Infrastructure.Configuration;
using KoreNet.Workspace.Infrastructure.Services;
using KoreNet.Workspace.Host.Tests.TestInfrastructure;
using Microsoft.Extensions.Logging.Abstractions;
using Microsoft.Extensions.Options;
using Xunit;

namespace KoreNet.Workspace.Host.Tests;

public sealed class WorkspaceLiveGatewayIntegrationTests
{
    [Fact]
    public async Task GetDashboardAsync_FailsClosed_WhenUpstreamReturnsNonSuccess()
    {
        await using var server = new LocalHttpCaptureServer(_ => (503, "{\"error\":\"down\"}", "application/json"));

        using var httpClient = new HttpClient();
        var options = BuildOptions(server.BaseAddress);
        var gateway = new WorkspaceLiveGateway(httpClient, options, NullLogger<WorkspaceLiveGateway>.Instance);

        var act = async () => await gateway.GetDashboardAsync("corr-upstream-status-001", CancellationToken.None);

        var ex = await act.Should().ThrowAsync<WorkspaceFailGateException>();
        ex.Which.Code.Should().Be(WorkspaceFailGateCodes.UpstreamCallFailed);
    }

    [Fact]
    public async Task GetDashboardAsync_FailsClosed_WhenUpstreamPayloadIsInvalidJson()
    {
        await using var server = new LocalHttpCaptureServer(_ => (200, "not-json", "text/plain"));

        using var httpClient = new HttpClient();
        var options = BuildOptions(server.BaseAddress);
        var gateway = new WorkspaceLiveGateway(httpClient, options, NullLogger<WorkspaceLiveGateway>.Instance);

        var act = async () => await gateway.GetDashboardAsync("corr-upstream-json-001", CancellationToken.None);

        var ex = await act.Should().ThrowAsync<WorkspaceFailGateException>();
        ex.Which.Code.Should().Be(WorkspaceFailGateCodes.UpstreamPayloadInvalid);
    }

    private static IOptions<WorkspaceLiveDependencyOptions> BuildOptions(Uri baseAddress)
    {
        var endpoint = new Uri(baseAddress, "live").ToString();

        return Options.Create(new WorkspaceLiveDependencyOptions
        {
            DashboardEndpoint = endpoint,
            WorkflowEndpoint = endpoint,
            AccountingEndpoint = endpoint,
            SignatureEndpoint = endpoint,
            AuditEndpoint = endpoint,
        });
    }
}